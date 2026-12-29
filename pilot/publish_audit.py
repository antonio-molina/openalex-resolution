"""Reconcile the published pilot against the private local validation receipts."""
import argparse
from collections import Counter
import json
from pathlib import Path

from .extract import GIB, RATE, TIB, check
from .publish_2026 import DEST, PRIOR, REGION, digest, read, SQL

STORAGE_RATE = 0.10


def audit(root, full):
    def result(stem):
        return read(root/'results'/f'{stem}.json')

    release = read(root/'release.json')
    payload = read(root/'payload-manifest.json')
    tables = read(root/'output-schema.json')
    check(release['manifest']['state']=='validated' and release['region']==REGION,'Missing validated release')
    check(release['manifest']['archive_sha256']==payload['source_archive_sha256'],'Archive provenance mismatch')
    check(set(tables)=={'work_versions','multiple_orcid_holds','authorship_assignments','proposed_author_groups',
                        'release_manifest'},'Missing publication object')
    check(all(t['tableReference']['datasetId']==DEST for t in tables.values()),'Wrong publication dataset')
    ledger = [json.loads(line) for line in (root/'publication-ledger.jsonl').read_text().splitlines()]
    events = Counter(event['event'] for event in ledger)
    check(events['dataset_created']==1 and events['view_created']==2 and
          events['load_actual']==3 and events['query_actual']==7,'Unexpected operation counts')
    check(all(not event.get('error') for event in ledger),'Failed job is present')
    submitted = {e['job'] for e in ledger if e['event'].endswith('_submitted')}
    done = {e['job'] for e in ledger if e['event'].endswith('_actual')}
    check(submitted==done,'Unreconciled jobs')
    for row in ledger:
        if row['event']!='query_plan':
            continue
        name = row['stage']
        path = SQL/('source_metadata.sql' if name.startswith('source_') else name+'.sql')
        check(digest(path)==row['query_hash'] and row['dry_bytes']<=row['cap']<=100*GIB,
              'Unexpected query or budget gate')
    for name,file in payload['files'].items():
        check(digest(root/'payload'/name)==file['sha256'],'Changed load input')
    checks = {r['shard']:{k:int(v) for k,v in r.items() if k!='shard'} for r in result('verify_shards')}
    check(checks==read(root/'expected-shards.json'),'Archive fingerprint mismatch')
    pin = read(root/'expected-source.json')
    check(result('source_before')==result('source_after')==[pin],'Source metadata mismatch')
    source = result('verify_source_keys')[0]
    check(int(source['errors'])==0 and int(source['works'])==full['works'] and
          int(source['positions'])==sum(full['statuses'].values()),'Source reconciliation mismatch')
    check({r['disposition']:int(r['occurrences']) for r in result('verify_assignments')}==full['statuses'],
          'Occurrence totals differ from pilot')
    g = result('verify_groups')[0]
    check(int(g['invalid'])==0 and int(g['group_count'])==int(full['metrics']['group_count']) and
          int(g['occurrences'])==int(full['metrics']['positions']),'Group invariants failed')
    holds = result('verify_holds')
    check(len(holds)==4 and all(int(h['endpoints'])==int(h['matched'])==int(h['distinct_proposals'])==2
                               and int(h['wrong_status'])==0 for h in holds),'Reviewed hold changed')
    query_events = [e for e in ledger if e['event']=='query_actual']
    billed = sum(e['billed_bytes'] for e in query_events)
    logical_bytes = sum(int(t.get('numBytes',0)) for t in tables.values())
    cost = billed*RATE/TIB
    month = logical_bytes/GIB*STORAGE_RATE
    return dict(billed_bytes=billed,query_jobs=len(query_events),load_jobs=events['load_actual'],
                estimated_query_usd=cost,logical_storage_bytes=logical_bytes,
                estimated_monthly_storage_usd=month,estimated_first_month_usd=cost+month,
                estimated_cumulative_with_first_month_usd=PRIOR+cost+month,
                validated_works=full['works'],validated_positions=sum(full['statuses'].values()),
                validated_groups=int(g['group_count']),validated_held_cases=len(holds))


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('run_directory',type=Path)
    parser.add_argument('--pilot',type=Path,default=Path('reports/pilot-full-2026/audit.json'))
    opt=parser.parse_args()
    print(json.dumps(audit(opt.run_directory,read(opt.pilot)),indent=2))
