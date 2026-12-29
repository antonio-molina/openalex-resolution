"""Reconcile deployment receipts and optionally read the live 2025 release marker."""
import argparse
from collections import Counter
import json
from pathlib import Path

from .extract import GIB, PROJECT, RATE, REGION, TIB, bq, check
from .publish_2025 import ANCHOR, ANCHOR_OBJECTS, DEST, SQL, cloud_snapshot, save, verify
from .publish_2026 import digest, parse, read
from .publish_audit import STORAGE_RATE

OBJECTS = {'work_versions', 'anchor_review', 'authorship_assignments', 'proposed_author_groups',
           'release_manifest'}


def audit(root, full):
    def result(stem):
        return read(root/'results'/f'{stem}.json')

    release = read(root/'release.json')
    manifest = release['manifest']
    payload = read(root/'payload-manifest.json')
    source = read(root/'expected-source.json')
    anchor = read(root/'expected-anchor.json')
    tables = read(root/'output-schema.json')
    check(release['dataset']==f'{PROJECT}:{DEST}' and release['region']==REGION
          and manifest['state']=='validated' and manifest['anchor_release']==ANCHOR,
          'Unexpected release marker')
    check(manifest['archive_sha256']==payload['source_archive_sha256']
          and manifest['anchor_archive_sha256']==anchor[0]['archive_sha256']
          and manifest['source_modified_ms']==int(source['last_modified_time']),
          'Archive and source provenance mismatch')
    check(set(tables)==OBJECTS and all(t['tableReference']['datasetId']==DEST for t in tables.values()),
          'Missing publication object or wrong destination')
    check(result('source_before')==result('source_after')==[source], 'Source metadata changed')
    check(result('anchor_before')==result('anchor_after')==anchor
          and read(root/'anchor-before.json')==read(root/'anchor-after.json'), '2026 release changed')
    verify(root,result,full)
    for row in result('verify_assignments'):
        group = full['metrics'].get(row['disposition'])
        expected_refs = int(group['group_count']) if group else int(row['occurrences'])
        check(int(row['proposals'])==expected_refs, 'An authorship lost its distinct standalone or group reference')

    entries = [json.loads(line) for line in (root/'publication-ledger.jsonl').read_text().splitlines()]
    events = Counter(event['event'] for event in entries)
    check(events['dataset_created']==1 and events['view_created']==2 and events['load_actual']==3,
          'Unexpected mutation counts')
    submitted = {e['job']:e for e in entries if e['event'].endswith('_submitted')}
    done = {e['job']:e for e in entries if e['event'].endswith('_actual')}
    check(submitted.keys()==done.keys() and len(submitted)==events['query_submitted']+events['load_submitted']
          and len(done)==events['query_actual']+events['load_actual'], 'Unreconciled jobs')
    plans = {}
    for entry in entries:
        stage = entry.get('stage','')
        if entry['event']=='query_plan':
            template = 'source_metadata' if stage.startswith('source_') else stage
            template = 'anchor_metadata' if stage in ('anchor_before','anchor_after') else template
            check(digest(SQL/f'{template}.sql')==entry['query_hash']
                  and entry['dry_bytes']<=entry['cap']<=100*GIB, 'Unexpected query or budget gate')
            plans[stage] = entry['cap']
        if entry['event']=='query_actual':
            check(entry['billed_bytes']<=plans[stage], 'Query exceeded its cap')
        if entry['event']=='load_actual':
            receipt = submitted[entry['job']]
            check(not entry.get('error') and not entry['bad_records'] and entry['rows']==receipt['rows'],
                  'Invalid load receipt')
    for name,file in payload['files'].items():
        check(digest(root/'payload'/name)==file['sha256'], 'Changed load input')
    query_events = [e for e in done.values() if e['event']=='query_actual']
    billed = sum(e['billed_bytes'] for e in query_events)
    logical_bytes = sum(int(t.get('numBytes',0)) for t in tables.values())
    cost = billed*RATE/TIB
    month = logical_bytes/GIB*STORAGE_RATE
    return dict(billed_bytes=billed,query_jobs=len(query_events),load_jobs=events['load_actual'],
                estimated_query_usd=cost,logical_storage_bytes=logical_bytes,
                estimated_monthly_storage_usd=month,estimated_first_month_usd=cost+month,
                estimated_cumulative_with_first_month_usd=full['cumulative_estimate_usd']+cost+month,
                works=manifest['works'],authorships=manifest['authorships'],
                matched_2026_groups=manifest['matched_2026_groups'],
                proposed_2025_groups=manifest['proposed_2025_groups'],
                flagged_2026_groups=manifest['flagged_2026_groups'])


def live(root):
    ref = f'{PROJECT}:{DEST}'
    dataset = cloud_snapshot(DEST, ())
    objects = parse(bq('ls',ref))
    names = {row['tableReference']['tableId'] for row in objects}
    check(names==OBJECTS, 'Unexpected published object list')
    selector = parse(bq('head','-n','1',f'{ref}.release_manifest'))
    expected = read(root/'release.json')['manifest']
    check(len(selector)==1 and all(str(selector[0][key])==str(expected[key]) for key in expected
                                  if key!='validated_at'), 'Live release manifest mismatch')
    check(cloud_snapshot(ANCHOR, ANCHOR_OBJECTS)==read(root/'anchor-after.json'), '2026 metadata changed')
    access = dataset['dataset'].get('access',[])
    public = sum(bool({'allUsers','allAuthenticatedUsers'} & {v for v in x.values() if isinstance(v,str)})
                 for x in access)
    check(public==0, 'Unexpected explicit public access')
    save(root/'live-verification.json',dict(region=REGION,objects=sorted(names),manifest_state='validated',
                                           explicit_public_access_entries=public,dataset_entry_count=len(access),
                                           anchor_metadata_unchanged=True))


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('run_directory',type=Path)
    parser.add_argument('--pilot',type=Path,default=Path('reports/pilot-match-2025/audit.json'))
    parser.add_argument('--live',action='store_true')
    options = parser.parse_args()
    report = audit(options.run_directory,read(options.pilot))
    save(options.run_directory/'audit.json',report)
    if options.live:
        live(options.run_directory)
    print(json.dumps(report,indent=2))
