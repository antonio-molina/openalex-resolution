"""Reconcile publication evidence, costs, and the live consolidated release."""
import argparse
from collections import Counter
import json
import os
from pathlib import Path

from .budget import CUMULATIVE_LIMIT_USD
from .consolidate_profiles import ROOT, published, release_fingerprint, result, snapshot
from .extract import GIB, PROJECT, RATE, REGION, TIB, bq, check
from .publish_2025 import cloud_snapshot, save
from .publish_2026 import ANALYSIS_LIMIT, RESERVE, digest, parse, read
from .publish_audit import STORAGE_RATE
from .publish_profiles import VIEWS, entries, template_for, verify
from .publish_profiles_payload import DEST, RUN

OBJECTS = {*VIEWS,'group_profiles','release_manifest'}


def audit(root,review):
    def saved(stem):
        return read(root/'results'/f'{stem}.json')

    approved = read(review/'audit.json')
    release = read(root/'release.json')
    marker = release['manifest']
    inputs = read(root/'payload-manifest.json')
    tables = read(root/'output-schema.json')
    source = result(review,'39metadata')
    expected_anchors = result(review,'39releases')
    check(release['dataset']==f'{PROJECT}:{DEST}' and release['region']==REGION and marker['state']=='validated'
          and marker['catalog_sha256']==inputs['source_catalog_sha256']==approved['review_catalog']['sha256']
          and (marker['publication_year_start'],marker['publication_year_end'])==(2014,2026),
          'Release provenance differs from approved input')
    pins = published(review)
    for year,label in ((2024,'2014_2024'),(2025,'2025'),(2026,'2026')):
        check(marker[f'anchor_{label}_release']==pins[year]['release_id']
              and marker[f'anchor_{label}_sha256']==pins[year]['archive_sha256'],'Published dependency differs from review')
    check(set(tables)==OBJECTS and all(v['tableReference']['datasetId']==DEST for v in tables.values()),
          'Missing publication object or wrong destination')
    check(saved('source_before')==saved('source_after')==source
          and saved('anchor_before')==saved('anchor_after')==expected_anchors
          and release_fingerprint(read(root/'anchors-before.json'))==release_fingerprint(read(root/'anchors-after.json')),
          'Existing release or source metadata changed')
    verify(saved,review,approved)
    rows = entries(root)
    counts = Counter(e['event'] for e in rows)
    check(counts['dataset_created']==1 and counts['view_created']==len(VIEWS)
          and sum(e['event']=='load_actual' and not e.get('error') for e in rows)==2,
          'Unexpected publication mutation count')
    submitted = {e['job']:e for e in rows if e['event'].endswith('_submitted')}
    done = {e['job']:e for e in rows if e['event'].endswith('_actual')}
    check(submitted.keys()==done.keys() and len(submitted)==counts['query_submitted']+counts['load_submitted']
          and len(done)==counts['query_actual']+counts['load_actual'],'Unreconciled jobs')
    plans = {}
    for entry in rows:
        stage = entry.get('stage','')
        if entry['event']=='query_plan':
            template = template_for(stage)
            if digest(template)!=entry['query_hash']:
                template = root/f'{stage}.{entry["query_hash"]}.sql'
            check(digest(template)==entry['query_hash'] and entry['dry_bytes']<=entry['cap']<=100*GIB,
                  'Query definition or byte cap differs from ledger')
            plans[stage] = entry['cap']
        elif entry['event']=='dry_error':
            template = template_for(stage)
            if digest(template)!=entry['query_hash']:
                template = root/f'{stage}.{entry["query_hash"]}.sql'
            check(digest(template)==entry['query_hash'],'Dry-run query definition differs from ledger')
        elif entry['event']=='query_actual':
            check(entry['billed_bytes']<=plans[stage] and entry.get('reservation') in (None,'unreserved'),
                  'Query exceeded its cap or pricing mode differs')
        elif entry['event']=='load_actual' and not entry.get('error'):
            receipt = submitted[entry['job']]
            check(not entry['bad_records'] and entry['rows']==receipt['rows'],'Invalid load receipt')
        elif entry['event']=='view_created':
            check(digest(template_for(stage))==entry['query_hash'],'View definition differs from ledger')
    check(digest(root/'payload'/inputs['file'])==inputs['sha256'],'Changed load input')
    billed = sum(e['billed_bytes'] for e in rows if e['event']=='query_actual')
    logical = sum(int(t.get('numBytes',0)) for t in tables.values())
    cost = billed*RATE/TIB
    month = logical/GIB*STORAGE_RATE
    cumulative = approved['cumulative_estimate_usd']+cost+month
    check(cost<=ANALYSIS_LIMIT and cumulative<=CUMULATIVE_LIMIT_USD-RESERVE,'Publication budget exceeded')
    return dict(billed_bytes=billed,query_jobs=counts['query_actual'],load_jobs=counts['load_actual'],
                estimated_query_usd=cost,logical_storage_bytes=logical,estimated_monthly_storage_usd=month,
                estimated_first_month_usd=cost+month,estimated_cumulative_with_first_month_usd=cumulative,
                **{k:marker[k] for k in ('works','authorships','grouped_profiles','grouped_authorships',
                                       'standalone_authorships','held_group_profiles')})


def live(root,review):
    ref = f'{PROJECT}:{DEST}'
    metadata = cloud_snapshot(DEST,())['dataset']
    objects = parse(bq('ls',ref))
    names = {r['tableReference']['tableId'] for r in objects}
    check(names==OBJECTS,'Unexpected live consolidated release objects')
    rows = parse(bq('head','-n','1',f'{ref}.release_manifest'))
    expected = read(root/'release.json')['manifest']
    check(len(rows)==1 and all(str(rows[0][k])==str(v) for k,v in expected.items() if k!='validated_at'),
          'Live release manifest differs from validation')
    check(release_fingerprint(snapshot(published(review)))==release_fingerprint(read(root/'anchors-after.json')),
          'Existing release metadata changed after validation')
    explicit_public = sum(any(isinstance(v,str) and v in {'allUsers','allAuthenticatedUsers'} for v in x.values())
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
        live(args.root,args.review)
    print(json.dumps(report,indent=2))
