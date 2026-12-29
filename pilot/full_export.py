"""Read the completed review table into a private, resumable local SQLite artifact."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import csv
import hashlib
import io
import json
import os
from pathlib import Path
import re
import sqlite3

from .extract import bq, check, PROJECT

STATUSES = dict(P='proposed_orcid_name',S='unresolved_single_account',N='unresolved_missing_name',
                U='unresolved_no_orcid',I='hold_invalid_orcid',T='hold_sensitive',
                G='hold_incomplete_or_group_name',C='hold_orcid_conflict',R='hold_repeated_name',
                D='hold_same_doi',V='hold_version_change')
CROSS_YEAR_STATUSES = dict(STATUSES,X='matched_2026_orcid_name',Y='hold_cross_year_doi')
HISTORY_STATUSES = dict(CROSS_YEAR_STATUSES,W='matched_2025_orcid_name')
HEADER = ['id','ts','dispositions','refs']
PAGE = 100000


def temporary_table(job_id):
    response = bq('show','-j',job_id)
    check(response.returncode==0,'Export table job unavailable')
    target = json.loads(response.stdout)['statistics']['query']['ddlTargetTable']
    check(target['projectId']==PROJECT and target['datasetId'].startswith('_'),'Wrong export table')
    return f"{PROJECT}:{target['datasetId']}.{target['tableId']}"


def export(root, cross_year=False, history=False):
    statuses = CROSS_YEAR_STATUSES if cross_year else STATUSES
    mode = '2025-to-2026-orcid-name-v2' if cross_year else '2026-orcid-name-v2'
    group_codes = 'PX' if cross_year else 'P'
    workers = 4
    if history:
        statuses, mode, group_codes = HISTORY_STATUSES, '2014-2024-to-2025-2026-orcid-name-v2', 'PWX'
        workers = 12
    def result(stem):
        return json.loads((root/'results'/f'{stem}.json').read_text())

    integrity = result('38export_check')[0]
    expected = int(integrity['works'])
    check(expected==int(integrity['distinct_works']) and int(integrity['errors'])==0,'Unverified source export')
    job_id = result('37review_export_temp')['job']
    table = temporary_table(job_id)
    dest = root/'review.sqlite3'
    check(not dest.exists(),'Review artifact already exists')
    working = root/'review.incomplete.sqlite3'
    positions = int(integrity['positions'])
    expect_status = {r['status']:int(r['occurrences']) for r in result('27summary')}
    with sqlite3.connect(working) as db:
        if history:
            db.execute('PRAGMA cache_size=-4194304')
        else:
            db.execute('PRAGMA cache_size=-262144')
        db.execute('CREATE TABLE IF NOT EXISTS metadata (property TEXT PRIMARY KEY,value TEXT NOT NULL)')
        if history:
            db.execute('CREATE TABLE IF NOT EXISTS works (id TEXT NOT NULL, version_utc TEXT NOT NULL, dispositions TEXT NOT NULL, refs BLOB NOT NULL)')
        else:
            db.execute('CREATE TABLE IF NOT EXISTS works (id TEXT PRIMARY KEY, version_utc TEXT NOT NULL, dispositions TEXT NOT NULL, refs BLOB NOT NULL) WITHOUT ROWID')
        db.execute('CREATE TABLE IF NOT EXISTS pages (offset INTEGER PRIMARY KEY, row_count INTEGER NOT NULL, occurrences INTEGER NOT NULL, empty_works INTEGER NOT NULL, statuses TEXT NOT NULL)')
        prior = db.execute("SELECT value FROM metadata WHERE property='export_job'").fetchone()
        check(not prior or prior[0]==job_id,'Partial database is from another export job')
        db.executemany('INSERT OR IGNORE INTO metadata VALUES (?,?)',
                       [('export_job',job_id),('format',mode),
                        ('status_codes',json.dumps(statuses))])
        check(db.execute("SELECT value FROM metadata WHERE property='format'").fetchone()[0]==mode,
              'Partial database uses another output format')
        db.commit()

        def fetch(offset):
            n = min(PAGE,expected-offset)
            for _ in range(3):
                output = bq('--format=csv','head','--table','--start_row='+str(offset),'--max_rows='+str(n),table)
                if output.returncode==0:
                    break
            check(output.returncode==0,f'Could not read page {offset}')
            reader = csv.reader(io.StringIO(output.stdout))
            check(next(reader,None)==HEADER,f'Unexpected CSV columns at {offset}')
            data = []
            counts = Counter()
            empty = 0
            for id,ts,codes,refs in reader:
                check(set(codes)<=statuses.keys() and len(refs)==64*sum(codes.count(c) for c in group_codes),
                      f'Invalid packed review row at offset {offset}')
                counts.update(codes)
                empty += not codes
                check(bool(id and ts),'Missing source key')
                data.append((id,ts,codes,bytes.fromhex(refs)))
            check(len(data)==n,f'BigQuery page truncated at offset {offset} ({len(data)} of {n})')
            return offset,data,sum(counts.values()),empty,counts

        done = {r[0] for r in db.execute('SELECT offset FROM pages')}
        offsets = [i for i in range(0,expected,PAGE) if i not in done]
        with ThreadPoolExecutor(max_workers=workers) as pool:
            for start in range(0,len(offsets),workers):
                for offset,data,total,empty,counts in pool.map(fetch,offsets[start:start+workers]):
                    if not history:
                        data.sort(key=lambda row:row[0])
                    with db:
                        db.executemany('INSERT INTO works VALUES (?,?,?,?)',data)
                        db.execute('INSERT INTO pages VALUES (?,?,?,?,?)',
                                   (offset,len(data),total,empty,json.dumps(counts)))
                    print(f'Archived {offset:,}–{offset+len(data)-1:,}',flush=True)
        if history:
            db.execute('CREATE UNIQUE INDEX IF NOT EXISTS works_id ON works(id)')
        counts = Counter()
        for (encoded,) in db.execute('SELECT statuses FROM pages'):
            counts.update(json.loads(encoded))
        observed = {statuses[k]:v for k,v in counts.items()}
        totals = db.execute('SELECT SUM(row_count),SUM(occurrences),SUM(empty_works) FROM pages').fetchone()
        check(totals==(expected,positions,int(integrity['empty_works'])) and
              observed==expect_status and db.execute('SELECT COUNT(*) FROM works').fetchone()[0]==expected,
              'Local export failed reconciliation')
        check(db.execute('PRAGMA quick_check').fetchone()==('ok',),'SQLite integrity check failed')
        db.commit()
    with working.open('rb') as f:
        digest = hashlib.file_digest(f,'sha256').hexdigest()
    working.replace(dest)
    (root/'archive-receipt.json').write_text(json.dumps(dict(
        job=job_id,works=expected,positions=positions,statuses=observed,sha256=digest,bytes=dest.stat().st_size,
        method='BigQuery tabledata reads into private SQLite, no query jobs'),indent=2)+'\n')


if __name__=='__main__':
    os.umask(0o077)
    parser = argparse.ArgumentParser()
    parser.add_argument('run_directory',type=Path)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument('--cross-year',action='store_true')
    modes.add_argument('--history',action='store_true')
    args = parser.parse_args()
    export(args.run_directory,args.cross_year,args.history)
