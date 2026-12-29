"""Reconcile the read-only 2025 match and its private results."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import sqlite3

from .budget import CUMULATIVE_LIMIT_USD
from .extract import RATE, TIB, GIB, check
from .full_export import CROSS_YEAR_STATUSES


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
        elif not path.exists():
            path = root/f'{stage}.sql'
        check(hashlib.sha256(path.read_bytes()).hexdigest()==row['sha256'],'Changed query file')
        if row['status']=='dry error':
            continue
        check(row['status'] in {'submitted','done','plan'},'Failed or unverified job')
        check(int(row['dry_bytes'])<=int(row['cap'])<=100*GIB,'Query exceeded cap')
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
    check(result('02release')==result('39release'),'Published release marker changed')
    prior = result('20prior_reconciled')[0]
    check(all(int(prior[k])==0 for k in ('key_errors','missing_refs','ref_errors','work_overlap')),
          'Published anchor mismatch')
    integrity = result('28integrity')[0]
    check(all(int(integrity[k])==0 for k in ('invalid_occurrences','invalid_groups','duplicate_work_groups')),
          'Assignment integrity failed')
    population = result('13check')[0]
    statuses = {r['status']:int(r['occurrences']) for r in result('27summary')}
    status_proposals = {r['status']:int(r['proposals']) for r in result('27summary')}
    check(sum(statuses.values())==int(population['positions'])==int(integrity['occurrences']),
          'Missing occurrence')
    check(sum(status_proposals.values())==int(integrity['unique_proposals']),'Duplicate provisional key')
    metrics = {row['status']:{k:int(v) for k,v in row.items() if k!='status'} for row in result('32metrics')}
    for status in ('matched_2026_orcid_name','proposed_orcid_name'):
        check(metrics[status]['positions']==statuses[status]
              and metrics[status]['group_count']==status_proposals[status],'Group total mismatch')
    impact = {k:int(v) for k,v in result('30conflict_counts')[0].items()}
    check(impact['anchors_extended']==metrics['matched_2026_orcid_name']['group_count'],
          'Incorrect anchor count')
    export = result('38export_check')[0]
    check(int(export['works'])==int(export['distinct_works'])==int(population['selected'])
          and int(export['positions'])==sum(statuses.values()) and int(export['errors'])==0,'Export mismatch')
    sizes = result('temp_sizes')
    check(set(sizes)=={r['purpose'] for r in jobs.values() if r['purpose'].endswith('_temp')},'Missing sizes')
    gib_days = sum(int(t['numBytes'])/GIB*
                   (int(t['expirationTime'])-int(t['creationTime']))/86400000 for t in sizes.values())
    cost = RATE*total/TIB
    storage = gib_days/300
    check(cost+storage+settings['prior']<=CUMULATIVE_LIMIT_USD and cost<=15,'Budget exceeded')
    if verify_archive:
        receipt = json.loads((root/'archive-receipt.json').read_text())
        archive = root/'review.sqlite3'
        with archive.open('rb') as f:
            check(hashlib.file_digest(f,'sha256').hexdigest()==receipt['sha256'],'Local archive changed')
        check(receipt['works']==int(export['works']) and receipt['statuses']==statuses
              and receipt['positions']==sum(statuses.values()),'Local receipt mismatch')
        with sqlite3.connect(archive.resolve().as_uri()+'?mode=ro',uri=True) as db:
            check(db.execute('SELECT COUNT(*) FROM works').fetchone()[0]==receipt['works']
                  and json.loads(db.execute("SELECT value FROM metadata WHERE property='status_codes'").fetchone()[0])
                  ==CROSS_YEAR_STATUSES,'Local database mismatch')
            prior_archive = root.parent/'pilot-full-2026'/'review.sqlite3'
            with prior_archive.open('rb') as f:
                check(hashlib.file_digest(f,'sha256').hexdigest()==result('02release')[0]['archive_sha256'],
                      'Local 2026 archive does not match the published release')
            with sqlite3.connect(prior_archive.resolve().as_uri()+'?mode=ro',uri=True) as prior_db:
                original_refs = {refs[i:i+32] for (refs,) in prior_db.execute("SELECT refs FROM works WHERE LENGTH(refs)>0")
                                 for i in range(0,len(refs),32)}
            linked, new = set(), set()
            for codes,refs in db.execute("SELECT dispositions,refs FROM works WHERE LENGTH(refs)>0"):
                pos = 0
                for code in codes:
                    if code in ('X','P'):
                        (linked if code=='X' else new).add(refs[pos:pos+32])
                        pos += 32
            check(len(linked)==metrics['matched_2026_orcid_name']['group_count']
                  and len(new)==metrics['proposed_orcid_name']['group_count']
                  and len(original_refs)==int(prior['groups_valid']) and linked<=original_refs
                  and not new.intersection(original_refs),'Local references do not reconcile to the 2026 release')
        anchor_receipt = json.loads((root/'anchor-review-receipt.json').read_text())
        with (root/'anchor_review.jsonl').open('rb') as f:
            check(hashlib.file_digest(f,'sha256').hexdigest()==anchor_receipt['sha256'],
                  'Anchor review archive changed')
        check(anchor_receipt['rows']==impact['anchors_flagged_for_review'],'Missing anchor review records')
    return dict(job_count=len(jobs),billed_bytes=total,
                processed_bytes=sum(int(r['processed'] or 0) for r in jobs.values()),
                slot_ms=sum(int(r['slot_ms'] or 0) for r in jobs.values()),
                temp_gib_days=gib_days,compute_usd=cost,storage_estimate_usd=storage,
                prior_usd=settings['prior'],cumulative_estimate_usd=settings['prior']+cost+storage,
                verified_local_archive=verify_archive,works=int(export['works']),
                empty_works=int(export['empty_works']),statuses=statuses,metrics=metrics,anchor_impact=impact)


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('run_directory',type=Path)
    parser.add_argument('--cloud-outputs-only',action='store_true')
    args = parser.parse_args()
    print(json.dumps(audit(args.run_directory,not args.cloud_outputs_only),indent=2))
