"""Reconcile the institution publication and verify its live BigQuery marker."""
import argparse
from collections import Counter
import json
import os
from pathlib import Path

from .budget import CUMULATIVE_LIMIT_USD
from .consolidate_profiles import release_fingerprint
from .extract import GIB, PROJECT, RATE, REGION, TIB, bq, check
from .institution_extract import evidence_snapshots
from .institution_scale import ROOT
from .publish_2025 import cloud_snapshot, save
from .publish_2026 import ANALYSIS_LIMIT, RESERVE, digest, parse, read
from .publish_audit import STORAGE_RATE
from .publish_institutions import TABLES, VIEWS, entries, snapshots, template_for, verify
from .publish_institutions_payload import DEST, RUN

OBJECTS = {*TABLES,*VIEWS,'release_manifest'}


def audit(root,review):
    def result(stem):
        return read(root/'results'/f'{stem}.json')

    approved = read(review/'audit.json')
    release = read(root/'release.json')
    marker = release['manifest']
    inputs = read(root/'payload-manifest.json')
    tables = read(root/'output-schema.json')
    scope_pin = read(review/'scope-receipt.json')
    check(release['dataset']==f'{PROJECT}:{DEST}' and release['region']==REGION and marker['state']=='validated'
          and marker['work_archive_sha256']==inputs['work_archive_sha256']==approved['archive']['sha256']
          and marker['profile_archive_sha256']==inputs['profile_archive_sha256']==approved['profile_archive']['sha256']
          and marker['importer_sha256']==scope_pin['sha256'] and marker['cumulative_budget_usd']==CUMULATIVE_LIMIT_USD,
          'Live release provenance differs from approved input')
    check(set(tables)==OBJECTS and all(v['tableReference']['datasetId']==DEST for v in tables.values()),
          'Missing publication object or wrong destination')
    check(read(root/'inputs-before.json')==read(root/'inputs-after.json')==read(review/'sources-after.json')
          and release_fingerprint(read(root/'anchors-before.json'))==release_fingerprint(read(root/'anchors-after.json')),
          'Existing release or source metadata changed')
    verify(result,review,approved)
    rows = entries(root)
    counts = Counter(e['event'] for e in rows)
    check(counts['dataset_created']==1 and counts['view_created']==len(VIEWS)
          and sum(e['event']=='load_actual' and not e.get('error') for e in rows)==len(TABLES)+1,
          'Unexpected publication mutation count')
    submitted = {e['job']:e for e in rows if e['event'].endswith('_submitted')}
    done = {e['job']:e for e in rows if e['event'].endswith('_actual')}
    check(submitted.keys()==done.keys() and len(submitted)==counts['query_submitted']+counts['load_submitted']
          and len(done)==counts['query_actual']+counts['load_actual'],'Unreconciled jobs')
    plans = {}
    for entry in rows:
        stage = entry.get('stage','')
        if entry['event'] in ('query_plan','dry_error'):
            template = template_for(root,stage)
            if digest(template)!=entry['query_hash']:
                template = root/f'{stage}.{entry["query_hash"]}.sql'
            check(digest(template)==entry['query_hash'],'Query definition differs from ledger')
            if entry['event']=='query_plan':
                check(entry['dry_bytes']<=entry['cap']<=100*GIB,'Query estimate exceeded cap')
                plans[stage] = entry['cap']
        elif entry['event']=='query_actual':
            check(entry['billed_bytes']<=plans[stage] and entry.get('reservation') in (None,'unreserved'),
                  'Query exceeded its cap or pricing mode differs')
        elif entry['event']=='load_actual' and not entry.get('error'):
            receipt = submitted[entry['job']]
            check(not entry['bad_records'] and entry['rows']==receipt['rows'],'Invalid load receipt')
        elif entry['event']=='view_created':
            check(digest(template_for(root,stage))==entry['query_hash'],'View definition differs from ledger')
    for item in inputs['payloads']:
        check(digest(root/'payload'/item['file'])==item['sha256'],'Changed load input')
    billed = sum(e['billed_bytes'] for e in rows if e['event']=='query_actual')
    logical = sum(int(t.get('numBytes',0)) for t in tables.values())
    cost = billed*RATE/TIB
    month = logical/GIB*STORAGE_RATE
    cumulative = approved['cumulative_estimate_usd']+cost+month
    check(cost<=ANALYSIS_LIMIT and cumulative<=CUMULATIVE_LIMIT_USD-RESERVE,'Publication budget exceeded')
    return dict(billed_bytes=billed,query_jobs=counts['query_actual'],load_jobs=counts['load_actual'],
                estimated_query_usd=cost,logical_storage_bytes=logical,estimated_monthly_storage_usd=month,
                estimated_first_month_usd=cost+month,estimated_cumulative_with_first_month_usd=cumulative,
                cumulative_budget_usd=CUMULATIVE_LIMIT_USD,**{k:marker[k] for k in ('works','authorships','explicit_claims',
                'proposed_claims','held_claims','unresolved_explicit_claims','positions_without_explicit_claims',
                'profile_institution_pairs','profiles_with_proposals')})


def live(root):
    ref = f'{PROJECT}:{DEST}'
    metadata = cloud_snapshot(DEST,())['dataset']
    objects = parse(bq('ls',ref))
    names = {r['tableReference']['tableId'] for r in objects}
    check(names==OBJECTS,'Unexpected institution release objects')
    rows = parse(bq('head','-n','1',f'{ref}.release_manifest'))
    expected = read(root/'release.json')['manifest']
    check(len(rows)==1 and all(str(rows[0][k])==str(v) for k,v in expected.items() if k!='validated_at'),
          'Live release manifest differs from validation')
    check(release_fingerprint(snapshots())==release_fingerprint(read(root/'anchors-after.json'))
          and evidence_snapshots()==read(root/'inputs-after.json'),'Existing releases or inputs changed after validation')
    public_access = {'allUsers','allAuthenticatedUsers'}
    explicit_public = sum(any(isinstance(v,str) and v in public_access for v in x.values())
                          for x in metadata.get('access',[]))
    check(explicit_public==0,'Unexpected explicit public access')
    batches = {}
    for entry in entries(root):
        if entry['event']!='load_actual':
            continue
        job = parse(bq('show','-j',entry['job']))
        stats = job['statistics']
        reservation = stats.get('reservation_id') or stats.get('reservationId') or stats.get('edition')
        check(reservation=='default-pipeline','Unexpected batch pricing mode')
        check(job['configuration']['load']['destinationTable']==dict(projectId=PROJECT,datasetId=DEST,
              tableId=entry['stage']),'Load job targeted a different table')
        batches[entry['job']] = dict(table=entry['stage'],reservation=reservation,
                                     rows=int(stats['load'].get('outputRows',0)))
    save(root/'load-pricing-verification.json',batches)
    save(root/'live-verification.json',dict(region=REGION,objects=sorted(names),manifest_state='validated',
                                           existing_release_metadata_unchanged=True,
                                           explicit_public_access_entries=explicit_public))


if __name__=='__main__':
    os.umask(0o077)
    parser = argparse.ArgumentParser()
    parser.add_argument('--root',type=Path,default=RUN)
    parser.add_argument('--review',type=Path,default=ROOT)
    parser.add_argument('--live',action='store_true')
    args = parser.parse_args()
    report = audit(args.root,args.review)
    save(args.root/'audit.json',report)
    if args.live:
        live(args.root)
    print(json.dumps(report,indent=2))
