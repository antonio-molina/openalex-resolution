"""Reconcile the full 2026 run without accessing BigQuery."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import sqlite3

from .budget import CUMULATIVE_LIMIT_USD
from .extract import RATE, TIB, check
from .full_export import STATUSES


def audit(root, verify_archive=True):
    def result(stem):
        return json.loads((root/'results'/f'{stem}.json').read_text())

    settings = json.loads((root/'settings.json').read_text())
    with (root/'cost-ledger.csv').open() as f:
        rows = list(csv.DictReader(f))
    jobs = {}
    total = 0
    for row in rows:
        stage = row['purpose']
        path = Path(row['path'])
        if row['status']=='dry error':
            path = root/f'{stage}.failed.sql'
        check(hashlib.sha256(path.read_bytes()).hexdigest()==row['sha256'],'Changed query file')
        if row['status']=='dry error':
            continue
        check(row['status'] in {'submitted','done','plan'},'Failed or unverified job')
        check(int(row['dry_bytes'])<=int(row['cap'])<=100*2**30,'Query exceeded cap')
        if row['status']=='submitted':
            check(row['job'] not in jobs,'Duplicate job')
            jobs[row['job']] = None
        if row['status']=='done':
            check(jobs[row['job']] is None and int(row['billed'])<=int(row['cap']),'Invalid billing')
            jobs[row['job']] = row
            total += int(row['billed'])
        check(float(row['cumulative_usd'])==RATE*total/TIB,'Ledger discrepancy')
    check(all(jobs.values()),'Outstanding jobs')
    check(result('01metadata')==result('39metadata'),'Source metadata changed')
    count = result('28integrity')[0]
    check(all(int(count[k])==0 for k in ('invalid_occurrences','invalid_groups','duplicate_work_groups')),
          'Invalid assignment structure')
    population = result('13check')[0]
    assignment = result('27summary')
    status = {x['status']:int(x['occurrences']) for x in assignment}
    check(sum(status.values())==int(count['occurrences'])==int(population['positions']),'Missing assignments')
    check(sum(int(x['proposals']) for x in assignment)==int(count['unique_proposals']),'Duplicate proposal key')
    metrics = result('32metrics')[0]
    check(int(metrics['positions'])==status['proposed_orcid_name']
          and int(metrics['group_count'])==int(count['proposed_groups']),'Group metrics mismatch')
    check(int(metrics['linked_pairs'])==sum(int(metrics[f]) for f in
          ('linked_same_seed','linked_cross_seed','links_with_missing_seed')),'Pair metrics mismatch')
    export = result('38export_check')[0]
    check(int(export['works'])==int(export['distinct_works'])==int(population['selected'])
          and int(export['positions'])==sum(status.values()) and int(export['errors'])==0,'Export mismatch')
    holds = result('36prior_holds_reconciled' if (root/'36prior_holds_reconciled.sql').exists()
                   else '36prior_holds')
    check(len(holds)==4 and all(int(h['endpoints'])==int(h['distinct_valid_accounts'])==
          int(h['distinct_proposals'])==2 for h in holds),'Previous conflict hold changed')
    sizes = result('temp_sizes')
    check(set(sizes)=={r['purpose'] for r in jobs.values() if r['purpose'].endswith('_temp')},'Missing sizes')
    gib_days = sum(int(t['numBytes'])/2**30*
                   (int(t['expirationTime'])-int(t['creationTime']))/86400000 for t in sizes.values())
    cost = RATE*total/TIB
    storage = gib_days/300
    check(cost+storage+settings['prior']<=CUMULATIVE_LIMIT_USD and cost<=15,'Budget exceeded')
    prior_joins = None
    if verify_archive:
        receipt = json.loads((root/'archive-receipt.json').read_text())
        archive = root/'review.sqlite3'
        with archive.open('rb') as f:
            check(hashlib.file_digest(f,'sha256').hexdigest()==receipt['sha256'],'Local archive changed')
        check(receipt['works']==int(export['works']) and receipt['statuses']==status
              and receipt['positions']==sum(status.values()),'Local receipt mismatch')
        with sqlite3.connect(archive.resolve().as_uri()+'?mode=ro',uri=True) as db:
            check(db.execute('SELECT COUNT(*) FROM works').fetchone()[0]==receipt['works']
                  and json.loads(db.execute("SELECT value FROM metadata WHERE property='status_codes'").fetchone()[0])
                  ==STATUSES,'Local database mismatch')
            previous = root.parent/'pilot-01-orcid'/'proposals'/'orcid_review.json'
            if previous.exists():
                prior = json.loads(previous.read_text())

                def reference(occurrence):
                    work,ts,offset = occurrence
                    row = db.execute('SELECT version_utc,dispositions,refs FROM works WHERE id=?',(work,)).fetchone()
                    check(row is not None and row[0][:19]==ts[:19].replace(' ','T')
                          and offset<len(row[1]),'Known case not found in local archive')
                    if row[1][offset]!='P':
                        return (work,offset)
                    index = row[1][:offset].count('P')
                    return row[2][index*32:(index+1)*32]

                prior_joins = []
                for item in prior['joins']:
                    refs = {reference(k) for k in item['members']}
                    check(len(refs)==1 and isinstance(next(iter(refs)),bytes),'Previously approved join not recovered')
                    prior_joins.append(dict(id=item['id'],positions=len(item['members'])))
                for hold in prior['holds']:
                    check(reference(hold['left'])!=reference(hold['right']),'Held pair linked in archive')
    return dict(job_count=len(jobs),billed_bytes=total,
                processed_bytes=sum(int(j['processed'] or 0) for j in jobs.values()),
                slot_ms=sum(int(j['slot_ms'] or 0) for j in jobs.values()),
                temp_gib_days=gib_days,compute_usd=cost,storage_estimate_usd=storage,
                prior_usd=settings['prior'],cumulative_estimate_usd=settings['prior']+cost+storage,
                verified_local_archive=verify_archive,prior_joins_recovered=prior_joins,works=int(export['works']),
                empty_works=int(export['empty_works']),statuses=status,metrics=metrics,conflict_cases=len(holds))


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('run_directory',type=Path)
    parser.add_argument('--cloud-outputs-only',action='store_true')
    args = parser.parse_args()
    print(json.dumps(audit(args.run_directory,not args.cloud_outputs_only),indent=2))
