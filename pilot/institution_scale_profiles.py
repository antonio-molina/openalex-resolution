"""Archive paper-supported institution summaries by consolidated profile."""
import argparse
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
import csv
import hashlib
import io
import json
import os
from pathlib import Path
import sqlite3

from .extract import bq, check
from .full_export import temporary_table
from .institution_scale import ROOT, stage_result
from .profile_bundle import readonly
from .publish_2025 import save

PAGE = 80_000
BUNDLE = 'profile-institution-review.sqlite3'
COLUMNS = ('profile_ref','institution_id','claims','works','first_observed','last_observed')


def export(root):
    expected = stage_result(root,'37profile_check')[0]
    check(not int(expected['errors']),'Unverified profile rollup')
    job = stage_result(root,'36xprofile_institutions_temp')['job']
    table = temporary_table(job)
    target = root/BUNDLE
    check(not target.exists(),'Profile affiliation archive already exists')
    working = root/'profile-institution-review.incomplete.sqlite3'
    with sqlite3.connect(working) as db:
        db.execute('''CREATE TABLE IF NOT EXISTS profile_institutions(profile_ref TEXT NOT NULL,
                   institution_id TEXT NOT NULL,claims INTEGER NOT NULL,works INTEGER NOT NULL,
                   first_observed TEXT NOT NULL,last_observed TEXT NOT NULL)''')
        db.execute('CREATE TABLE IF NOT EXISTS input(job TEXT PRIMARY KEY)')
        db.execute('INSERT OR IGNORE INTO input VALUES (?)',(job,))
        check(db.execute('SELECT job FROM input').fetchall()==[(job,)],'Partial profile archive uses a different job')
        db.execute('CREATE TABLE IF NOT EXISTS pages(start_at INTEGER PRIMARY KEY,rows INTEGER,shards TEXT)')
        db.commit()

        def counters():
            return dict(pairs=0,h1=0,h2=0,h3=0,h4=0)

        def page(offset):
            n = min(PAGE,int(expected['pairs'])-offset)
            for _ in range(3):
                response = bq('--format=csv','head','--table','--start_row='+str(offset),'--max_rows='+str(n),table)
                if response.returncode==0:
                    break
            check(response.returncode==0,f'Could not read profile rollup page {offset}')
            reader = csv.reader(io.StringIO(response.stdout))
            check(tuple(next(reader,()))==COLUMNS,'Unexpected profile rollup schema')
            rows = []
            shards = defaultdict(counters)
            for row in reader:
                ref,inst,claims,works,first,last = row
                check(len(ref)==64 and inst.startswith('I') and first<=last and int(claims)>=int(works)>0,
                      'Invalid profile affiliation rollup row')
                shard = shards[ref[:2]]
                shard['pairs'] += 1
                sig = hashlib.sha256('|'.join(row).encode()).hexdigest()
                for i in range(4):
                    shard[f'h{i+1}'] ^= int(sig[i*15:i*15+15],16)
                rows.append((ref,inst,int(claims),int(works),first,last))
            check(len(rows)==n,f'Truncated profile rollup page {offset}')
            return offset,rows,shards

        done = {r[0] for r in db.execute('SELECT start_at FROM pages')}
        offsets = [i for i in range(0,int(expected['pairs']),PAGE) if i not in done]
        with ThreadPoolExecutor(max_workers=4) as pool:
            for start in range(0,len(offsets),4):
                for offset,rows,shards in pool.map(page,offsets[start:start+4]):
                    with db:
                        db.executemany('INSERT INTO profile_institutions VALUES (?,?,?,?,?,?)',rows)
                        db.execute('INSERT INTO pages VALUES (?,?,?)',(offset,len(rows),json.dumps(shards)))
                    print(f'Archived profile affiliation pairs {offset:,}–{offset+len(rows)-1:,}',flush=True)
        merged = defaultdict(counters)
        for (page_shards,) in db.execute('SELECT shards FROM pages'):
            for shard,values in json.loads(page_shards).items():
                merged[shard]['pairs'] += values['pairs']
                for k in ('h1','h2','h3','h4'):
                    merged[shard][k] ^= values[k]
        proof = {r['shard']:{k:int(v) for k,v in r.items() if k!='shard'}
                 for r in stage_result(root,'37xprofile_shards')}
        check(dict(merged)==proof and db.execute('SELECT SUM(rows) FROM pages').fetchone()[0]==int(expected['pairs']),
              'Local profile rollup does not match the BigQuery fingerprints')
        db.execute('CREATE UNIQUE INDEX IF NOT EXISTS profile_institution_key ON profile_institutions(profile_ref,institution_id)')
        check(db.execute('PRAGMA quick_check').fetchone()==('ok',),'Profile rollup SQLite integrity check failed')
        db.commit()
    with working.open('rb') as f:
        checksum = hashlib.file_digest(f,'sha256').hexdigest()
    working.replace(target)
    save(root/'profile-archive-receipt.json',dict(job=job,filename=BUNDLE,sha256=checksum,bytes=target.stat().st_size,
         pairs=int(expected['pairs']),profiles=int(expected['profiles']),claims=int(expected['claims']),
         verified_shards=len(merged),method='BigQuery tabledata reads, no query jobs'))


def lookup(root,ref):
    with sqlite3.connect(readonly(root/BUNDLE),uri=True) as db:
        db.row_factory = sqlite3.Row
        return [dict(row) for row in db.execute(
            'SELECT * FROM profile_institutions WHERE profile_ref=? ORDER BY institution_id',(ref.upper(),))]


if __name__=='__main__':
    os.umask(0o077)
    parser = argparse.ArgumentParser()
    parser.add_argument('--root',type=Path,default=ROOT)
    parser.add_argument('--profile')
    opts = parser.parse_args()
    if opts.profile:
        print(json.dumps(lookup(opts.root,opts.profile),indent=2))
    else:
        export(opts.root)
