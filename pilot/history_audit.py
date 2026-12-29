"""Reconcile the historical match, local archives, source pins, and cost ledger."""
import argparse
from collections import Counter
import csv
import json
from pathlib import Path
import sqlite3

from .budget import CUMULATIVE_LIMIT_USD
from .extract import GIB, RATE, TIB, check
from .full_export import HISTORY_STATUSES
from .match_history import ROOT, pins, read
from .publish_2026 import digest


def costs(root):
    with (root/'cost-ledger.csv').open() as f:
        rows = list(csv.DictReader(f))
    jobs = {}
    total = 0
    for row in rows:
        stage = row['purpose']
        path = Path(row['path'])
        if digest(path)!=row['sha256']:
            path = root/f'{stage}.{row["sha256"]}.sql'
        check(digest(path)==row['sha256'],'Changed query file')
        if row['status'] in ('dry error','blocked'):
            continue
        check(row['status'] in {'submitted','done','plan','error'},'Unverified job')
        check(int(row['dry_bytes'])<=int(row['cap'])<=100*GIB,'Query estimate exceeded cap')
        if row['status']=='submitted':
            check(row['job'] not in jobs,'Duplicate job')
            jobs[row['job']] = None
        if row['status'] in ('done','error'):
            check(jobs[row['job']] is None and int(row['billed'])<=int(row['cap']),'Invalid billing')
            jobs[row['job']] = row
            total += int(row['billed'])
        check(float(row['cumulative_usd'])==RATE*total/TIB,'Ledger discrepancy')
    check(all(jobs.values()),'Outstanding jobs')
    sizes = read(root,'temp_sizes')
    check(set(sizes)=={r['purpose'] for r in jobs.values() if r['purpose'].endswith('_temp')
                       and r['status']=='done'},'Missing temporary storage metadata')
    gib_days = sum(int(t['numBytes'])/GIB*(int(t['expirationTime'])-int(t['creationTime']))/86400000
                   for t in sizes.values())
    cost = RATE*total/TIB
    storage = gib_days/300
    prior = json.loads((root/'settings.json').read_text())['prior']
    check(cost<=15 and cost+storage<=CUMULATIVE_LIMIT_USD-prior-4,'Budget exceeded')
    return dict(job_count=len(jobs),billed_bytes=total,compute_usd=cost,storage_estimate_usd=storage,
                temp_gib_days=gib_days,prior_usd=prior,cumulative_estimate_usd=prior+cost+storage,
                slot_ms=sum(int(r['slot_ms'] or 0) for r in jobs.values()),
                processed_bytes=sum(int(r['processed'] or 0) for r in jobs.values()))


def groups(path, codes):
    refs_by_code = {c:set() for c in codes}
    with sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True) as db:
        for dispositions,refs in db.execute('SELECT dispositions,refs FROM works WHERE LENGTH(refs)>0'):
            ref_offset = 0
            for code in dispositions:
                if code in refs_by_code:
                    refs_by_code[code].add(refs[ref_offset:ref_offset+32])
                    ref_offset += 32
            check(ref_offset==len(refs),'Incorrect local reference encoding')
    return refs_by_code


def verify_archives(root, export, statuses, metrics):
    receipt = json.loads((root/'archive-receipt.json').read_text())
    archive = root/'review.sqlite3'
    check(digest(archive)==receipt['sha256'] and receipt['works']==int(export['works'])
          and receipt['positions']==int(export['positions']) and receipt['statuses']==statuses,
          'Local work archive differs from review totals')
    archives = {2025:root.parent/'pilot-match-2025/review.sqlite3',
                2026:root.parent/'pilot-full-2026/review.sqlite3'}
    for release in read(root,'02releases'):
        year = int(release['release_id'].split('_')[-2])
        check(digest(archives[year])==release['archive_sha256'],'Published input archive changed')
    pinned_2026 = groups(archives[2026],'P')['P']
    pinned_2025 = groups(archives[2025],'PX')
    check(not pinned_2025['P'].intersection(pinned_2026) and pinned_2025['X']<=pinned_2026,
          'Published group lineage differs from local anchors')
    observed = groups(archive,'PWX')
    check(observed['W']<=pinned_2025['P'] and observed['X']<=pinned_2026
          and observed['P'].isdisjoint(pinned_2026)
          and not observed['P'].intersection(pinned_2025['P']),'New or linked group references differ from the releases')
    check(all(len(observed[c])==metrics[HISTORY_STATUSES[c]]['group_count'] for c in observed),
          'Distinct local group count differs from the cloud audit')
    held = json.loads((root/'anchor-review-receipt.json').read_text())
    hold_path = root/'anchor_review.jsonl'
    check(digest(hold_path)==held['sha256'] and held['by_year']==read(root,'35hold_summary'),
          'Local hold archive changed')
    with hold_path.open() as f:
        for line in f:
            entry = json.loads(line)
            ref = bytes.fromhex(entry['published_ref'])
            code = 'W' if int(entry['origin_year'])==2025 else 'X'
            check(ref not in observed[code],'A held reference acquired a local assignment')


def audit(root, verify_archive):
    pins(root)
    check(read(root,'01metadata')==read(root,'39metadata') and read(root,'02releases')==read(root,'39releases'),
          'Source or published releases changed')
    for stage in ('20prior_reconciled','23version_check','24reviewed_anchors','28integrity','38export_check'):
        check(all(int(row['errors'])==0 for row in read(root,stage)),f'Integrity failed at {stage}')
    population = read(root,'13check')[0]
    export = read(root,'38export_check')[0]
    statuses = {r['status']:int(r['occurrences']) for r in read(root,'27summary')}
    counts = {r['status']:int(r['proposals']) for r in read(root,'27summary')}
    metrics = {row['status']:{k:int(v) for k,v in row.items() if k!='status'} for row in read(root,'32metrics')}
    check(sum(statuses.values())==int(population['positions'])==int(export['positions'])
          ==int(read(root,'28integrity')[0]['occurrences'])
          and int(population['selected'])==int(export['works'])==int(export['distinct_works']),
          'Source and review totals disagree')
    check(all(v['positions']==statuses[k] and v['group_count']==counts[k] for k,v in metrics.items())
          and sum(v['group_count'] for v in metrics.values())==int(read(root,'28integrity')[0]['proposed_groups']),
          'Group totals disagree')
    annual = {int(r['year']):{k:int(v) for k,v in r.items() if k!='year'} for r in read(root,'36annual_summary')}
    totals = Counter()
    for r in read(root,'38yearly_assignments'):
        annual[int(r['year'])].setdefault('statuses',{})[HISTORY_STATUSES[r['code']]] = int(r['occurrences'])
        totals[HISTORY_STATUSES[r['code']]] += int(r['occurrences'])
    check(annual.keys()==set(range(2014,2025)) and +totals==statuses
          and all(sum(v['statuses'].values())==v['positions'] for v in annual.values())
          and all(sum(v[k] for v in annual.values())==int(export[k]) for k in ('works','positions','empty_works')),
          'Year-by-year totals disagree')
    holds = read(root,'35hold_summary')
    check(all(not int(row['wrongly_accepted']) for row in holds),'A held group had a new assignment')
    if verify_archive:
        verify_archives(root,export,statuses,metrics)
    return dict(**costs(root),works=int(export['works']),empty_works=int(export['empty_works']),
                statuses=statuses,metrics=metrics,annual=annual,anchor_holds=holds,
                verified_local_archive=verify_archive)


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--cloud-outputs-only',action='store_true')
    args = parser.parse_args()
    print(json.dumps(audit(ROOT,not args.cloud_outputs_only),indent=2))
