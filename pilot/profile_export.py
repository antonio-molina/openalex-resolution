"""Export the verified group profiles to a private, resumable local stage."""
import argparse
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
import csv
import io
import json
import os
from pathlib import Path
import sqlite3

from .consolidate_profiles import ROOT, result
from .extract import bq, check
from .full_export import temporary_table
from .profile_bundle import PROFILE_COLUMNS, PROFILE_SCHEMA, PROFILE_STAGE
from .publish_payload import sha

PAGE = 50_000


def export(root):
    csv.field_size_limit(2**24)
    summary = result(root,'21profile_check')[0]
    expected = int(summary['profiles'])
    check(expected==int(summary['exported_profiles']) and not int(summary['errors']),'Unverified profile input')
    job = result(root,'26final_profiles_temp')['job']
    table = temporary_table(job)
    stage = root/PROFILE_STAGE
    with sqlite3.connect(stage) as db:
        db.execute(PROFILE_SCHEMA.replace('CREATE TABLE','CREATE TABLE IF NOT EXISTS',1))
        db.execute('CREATE TABLE IF NOT EXISTS pages(start_at INTEGER PRIMARY KEY,rows INTEGER,shards TEXT)')
        db.execute('CREATE TABLE IF NOT EXISTS input(job TEXT PRIMARY KEY)')
        db.execute('INSERT OR IGNORE INTO input VALUES (?)',(job,))
        check(db.execute('SELECT job FROM input').fetchall()==[(job,)],'Partial profile stage uses a different cloud job')
        db.commit()

        def page(offset):
            n = min(PAGE,expected-offset)
            for _ in range(3):
                response = bq('--format=csv','head','--table','--start_row='+str(offset),'--max_rows='+str(n),table)
                if response.returncode==0:
                    break
            check(response.returncode==0,f'Could not read profile export page {offset}')
            reader = csv.reader(io.StringIO(response.stdout))
            check(tuple(next(reader,()))==PROFILE_COLUMNS,'Unexpected profile export columns')
            rows = []
            shards = defaultdict(lambda:dict(n=0,h1=0,h2=0,h3=0,h4=0))
            for row in reader:
                check(len(row)==len(PROFILE_COLUMNS),'Profile export field count mismatch')
                ref,name,orcid,state = row[:4]
                numbers = [int(x) for x in row[4:12]]
                year,works,authorships,first,last,historical,year_2025,year_2026 = numbers
                by_year,aliases = map(json.loads,row[12:])
                check(len(ref)==64 and ref==ref.upper() and name and orcid and state in ('grouped','grouped_on_hold')
                      and year in (2024,2025,2026) and 2014<=first<=last<=2026,
                      'Invalid profile identity or provenance')
                check(works==authorships==historical+year_2025+year_2026==sum(y['works'] for y in by_year)
                      ==sum(y['authorships'] for y in by_year)==sum(a['authorships'] for a in aliases)
                      and by_year[0]['year']==first and by_year[-1]['year']==last and aliases[0]['name']==name,
                      'Profile aliases or annual statistics do not reconcile')
                sig = sha('|'.join(row))
                shard = shards[ref[:2]]
                shard['n'] += 1
                for i in range(4):
                    shard[f'h{i+1}'] ^= int(sig[i*15:i*15+15],16)
                rows.append((*row[:4],*numbers,*row[12:]))
            check(len(rows)==n,f'Truncated profile page {offset}')
            return offset,rows,shards

        done = {r[0] for r in db.execute('SELECT start_at FROM pages')}
        offsets = [i for i in range(0,expected,PAGE) if i not in done]
        with ThreadPoolExecutor(max_workers=8) as pool:
            for start in range(0,len(offsets),8):
                for offset,rows,shards in pool.map(page,offsets[start:start+8]):
                    with db:
                        db.executemany('INSERT INTO group_profiles VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)',rows)
                        db.execute('INSERT INTO pages VALUES (?,?,?)',(offset,len(rows),json.dumps(shards)))
                    print(f'Archived profiles {offset:,}–{offset+len(rows)-1:,}',flush=True)
        merged = defaultdict(lambda:dict(n=0,h1=0,h2=0,h3=0,h4=0))
        for (page_shards,) in db.execute('SELECT shards FROM pages'):
            for shard,values in json.loads(page_shards).items():
                merged[shard]['n'] += values['n']
                for key in ('h1','h2','h3','h4'):
                    merged[shard][key] ^= values[key]
        proof = {r['shard']:{k:int(v) for k,v in r.items() if k!='shard'}
                 for r in result(root,'28profile_shards')}
        check(dict(merged)==proof and db.execute('SELECT COUNT(*) FROM group_profiles').fetchone()[0]==expected,
              'Local profile export differs from cloud fingerprints')
        db.execute('CREATE UNIQUE INDEX IF NOT EXISTS staged_profile_ref ON group_profiles(profile_ref)')
        check(db.execute('PRAGMA quick_check').fetchone()==('ok',),'Profile SQLite integrity failed')
        db.commit()
    (root/'profile-export-receipt.json').write_text(json.dumps(dict(job=job,profiles=expected,
          verified_shards=len(merged),method='BigQuery tabledata reads, no query jobs'),indent=2)+'\n')


if __name__=='__main__':
    os.umask(0o077)
    parser = argparse.ArgumentParser()
    parser.add_argument('--root',type=Path,default=ROOT)
    export(parser.parse_args().root)
