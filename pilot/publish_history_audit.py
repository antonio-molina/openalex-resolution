"""Reconcile the historical publication and verify the live BigQuery marker."""
import argparse
from collections import Counter
import json
import os
from pathlib import Path

from .budget import CUMULATIVE_LIMIT_USD
from .extract import GIB, PROJECT, RATE, REGION, TIB, bq, check
from .publish_2025 import cloud_snapshot, save
from .publish_2026 import ANALYSIS_LIMIT, RESERVE, digest, parse, read
from .publish_audit import STORAGE_RATE
from .publish_history import BASE_OBJECTS, DEST, ledger, releases_snapshot, template_for, verify

OBJECTS = {*BASE_OBJECTS,'anchor_review'}


def audit(root, full):
    def result(stem):
        return read(root/'results'/f'{stem}.json')

    release = read(root/'release.json')
    marker = release['manifest']
    inputs = read(root/'payload-manifest.json')
    tables = read(root/'output-schema.json')
    releases = read(root/'expected-releases.json')
    source = read(root/'expected-source.json')
    before = read(root/'anchors-before.json')
    after = read(root/'anchors-after.json')
    check(release['dataset']==f'{PROJECT}:{DEST}' and release['region']==REGION
          and marker['state']=='validated'
          and marker['archive_sha256']==inputs['source_archive_sha256']
          and marker['hold_archive_sha256']==inputs['reviewed_holds_sha256']
          and marker['source_modified_ms']==int(source['last_modified_time'])
          and (marker['publication_year_start'],marker['publication_year_end'])==(2014,2024),
          'Release provenance differs from the reviewed inputs')
    check(marker['works']==full['works'] and marker['authorships']==sum(full['statuses'].values())
          and marker['flagged_published_groups']==sum(int(r['flagged_groups']) for r in full['anchor_holds']),
          'Release marker counts differ from the historical review')
    for origin in releases:
        year = int(origin['release_id'].split('_')[-2])
        check(marker[f'anchor_{year}_release']==origin['release_id']
              and marker[f'anchor_{year}_archive_sha256']==origin['archive_sha256']
              and marker[f'matched_{year}_groups']==full['metrics'][f'matched_{year}_orcid_name']['group_count'],
              'Published anchor reference differs from the approved release')
    check(set(tables)==OBJECTS and all(t['tableReference']['datasetId']==DEST for t in tables.values()),
          'Missing publication object or wrong destination')
    check(before==after and result('anchor_before')==result('anchor_after')==releases,
          'Existing release metadata changed')
    check(result('source_before')==result('source_after')==[source],'Raw source changed')
    verify(root,result,full)
    entries = ledger(root)
    counts = Counter(e['event'] for e in entries)
    check(counts['dataset_created']==1 and counts['view_created']==2 and
          sum(e['event']=='load_actual' and not e.get('error') for e in entries)==3,
          'Unexpected publication mutation count')
    submitted = {e['job']:e for e in entries if e['event'].endswith('_submitted')}
    done = {e['job']:e for e in entries if e['event'].endswith('_actual')}
    check(submitted.keys()==done.keys() and len(submitted)==counts['query_submitted']+counts['load_submitted']
          and len(done)==counts['query_actual']+counts['load_actual'],'Unreconciled jobs')
    plans = {}
    for entry in entries:
        stage = entry.get('stage','')
        if entry['event']=='query_plan':
            template = template_for(stage)
            if digest(template)!=entry['query_hash']:
                template = root/f'{stage}.{entry["query_hash"]}.sql'
            check(digest(template)==entry['query_hash'] and entry['dry_bytes']<=entry['cap']<=100*GIB,
                  'Query definition or byte cap differs from ledger')
            plans[stage] = entry['cap']
        elif entry['event']=='query_actual':
            check(entry['billed_bytes']<=plans[stage] and entry.get('reservation') in (None,'unreserved'),
                  'Query exceeded its cap or pricing mode changed')
        elif entry['event']=='load_actual' and not entry.get('error'):
            receipt = submitted[entry['job']]
            check(not entry['bad_records'] and entry['rows']==receipt['rows'],'Invalid load receipt')
        elif entry['event']=='view_created':
            check(digest(template_for(stage))==entry['query_hash'],'View definition differs from ledger')
    for name,file in inputs['files'].items():
        check(digest(root/'payload'/name)==file['sha256'],'Changed load input')
    billed = sum(e['billed_bytes'] for e in entries if e['event']=='query_actual')
    logical = sum(int(t.get('numBytes',0)) for t in tables.values())
    cost = billed*RATE/TIB
    month = logical/GIB*STORAGE_RATE
    cumulative = full['cumulative_estimate_usd']+cost+month
    check(cost<=ANALYSIS_LIMIT and cumulative<=CUMULATIVE_LIMIT_USD-RESERVE,'Publication budget exceeded')
    return dict(billed_bytes=billed,query_jobs=counts['query_actual'],load_jobs=counts['load_actual'],
                estimated_query_usd=cost,logical_storage_bytes=logical,estimated_monthly_storage_usd=month,
                estimated_first_month_usd=cost+month,estimated_cumulative_with_first_month_usd=cumulative,
                works=marker['works'],authorships=marker['authorships'],
                matched_2025_groups=marker['matched_2025_groups'],matched_2026_groups=marker['matched_2026_groups'],
                proposed_historical_groups=marker['proposed_historical_groups'],
                flagged_published_groups=marker['flagged_published_groups'])


def live(root):
    ref = f'{PROJECT}:{DEST}'
    metadata = cloud_snapshot(DEST, ())['dataset']
    objects = parse(bq('ls',ref))
    names = {row['tableReference']['tableId'] for row in objects}
    check(names==OBJECTS,'Unexpected live historical release objects')
    rows = parse(bq('head','-n','1',f'{ref}.release_manifest'))
    expected = read(root/'release.json')['manifest']
    check(len(rows)==1 and all(str(rows[0][k])==str(v) for k,v in expected.items() if k!='validated_at'),
          'Live release marker differs from validation')
    check(releases_snapshot()==read(root/'anchors-after.json'),'Published 2025 or 2026 metadata changed')
    public_access = {'allUsers','allAuthenticatedUsers'}
    explicit_public = sum(any(isinstance(v,str) and v in public_access for v in x.values())
                          for x in metadata.get('access',[]))
    check(explicit_public==0,'Unexpected explicit public access')
    batches = {}
    for entry in ledger(root):
        if entry['event']!='load_actual':
            continue
        job = parse(bq('show','-j',entry['job']))
        stats = job['statistics']
        reservation = stats.get('reservation_id') or stats.get('reservationId') or stats.get('edition')
        check(reservation=='default-pipeline','Unexpected batch pricing mode')
        check(job['configuration']['load']['destinationTable']==dict(projectId=PROJECT,datasetId=DEST,
              tableId=entry['stage']), 'Live batch job targeted a different table')
        batches[entry['job']] = dict(table=entry['stage'],reservation=reservation,
                                     rows=int(stats['load'].get('outputRows',0)),slot_ms=int(stats.get('totalSlotMs',0)))
    save(root/'load-pricing-verification.json',batches)
    save(root/'live-verification.json',dict(region=REGION,objects=sorted(names),manifest_state='validated',
                                           existing_release_metadata_unchanged=True,
                                           explicit_public_access_entries=explicit_public))


if __name__=='__main__':
    os.umask(0o077)
    parser = argparse.ArgumentParser()
    parser.add_argument('run_directory',type=Path)
    parser.add_argument('--reviewed',type=Path,default=Path('reports/pilot-match-2014-2024/audit.json'))
    parser.add_argument('--live',action='store_true')
    args = parser.parse_args()
    report = audit(args.run_directory,read(args.reviewed))
    save(args.run_directory/'audit.json',report)
    if args.live:
        live(args.run_directory)
    print(json.dumps(report,indent=2))
