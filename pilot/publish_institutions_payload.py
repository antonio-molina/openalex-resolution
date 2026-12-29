"""Convert the verified institution review archives into bounded batch load files."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import gzip
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys

from .extract import check
from .institution_scale import ROOT
from .institution_scale_archive import BUNDLE as WORK_BUNDLE,COLUMNS as WORK_COLUMNS
from .institution_scale_profiles import BUNDLE as PROFILE_BUNDLE,COLUMNS as PROFILE_COLUMNS
from .profile_bundle import readonly
from .publish_2025 import save
from .publish_2026 import digest, now, read

DEST = 'openalex_resolution_sept26_institutions_2014_2026_v1'
RUN = Path('reports/publish-institutions-2014-2026-v1')
SHARDS = 6
WORK_SCHEMA = list(zip(WORK_COLUMNS,('INTEGER','TIMESTAMP','INTEGER','STRING'),strict=True))
PROFILE_SCHEMA = list(zip(PROFILE_COLUMNS,('STRING','STRING','INTEGER','INTEGER','DATE','DATE'),strict=True))


def pack(archive, target, table, columns, first, last):
    path = target/f'{table}.json.gz'
    sql = 'SELECT '+','.join(columns)+' FROM '+('work_decisions' if first else 'profile_institutions')
    args = ()
    if first:
        sql += ' WHERE rowid BETWEEN ? AND ? ORDER BY rowid'
        args = (first,last)
    count = 0
    with sqlite3.connect(readonly(archive),uri=True) as db, gzip.open(path,'wt',compresslevel=3,encoding='utf-8') as out:
        for record in db.execute(sql,args):
            out.write(json.dumps(dict(zip(columns,record,strict=True)),separators=(',',':'))+'\n')
            count += 1
    check(count==last-first+1 if first else count==last,'Payload row count differs from the approved archive')
    size = path.stat().st_size
    check(size<4_000_000_000,'Compressed payload exceeds the BigQuery file limit')
    item = dict(table=table,file=path.name,bytes=size,sha256=digest(path),rows=count)
    return item


def pack_worker(job):
    archive,target,table,_,first,last = job
    code = '''
import json,sys
from pathlib import Path
from pilot.publish_institutions_payload import pack, WORK_COLUMNS, PROFILE_COLUMNS
archive,target,table,first,last = sys.argv[1:]
first,last = int(first),int(last)
item = pack(Path(archive),Path(target),table,WORK_COLUMNS if first else PROFILE_COLUMNS,first,last)
print(json.dumps(item))
'''
    result = subprocess.run([sys.executable,'-c',code,str(archive),str(target),table,str(first),str(last)],
                            capture_output=True,text=True,check=True)
    item = json.loads(result.stdout)
    print(f"{table}: {item['rows']:,} rows, {item['bytes']:,} bytes",flush=True)
    return item


def prepare(review,root):
    root.mkdir(exist_ok=True,parents=True)
    target = root/'payload'
    target.mkdir(exist_ok=True)
    approved = read(review/'audit.json')
    work,profiles = review/WORK_BUNDLE,review/PROFILE_BUNDLE
    for path,receipt in ((work,approved['archive']),(profiles,approved['profile_archive'])):
        check(path.name==receipt['filename'] and path.stat().st_size==receipt['bytes']
              and digest(path)==receipt['sha256'],'Approved review archive changed')
    check(approved['archive']['works']==approved['scope']['eligible_works']==approved['works']
          and approved['archive']['authorships']==approved['scope']['eligible_positions']==approved['authorships']
          and approved['archive']['explicit_claims']==approved['explicit_claims']
          and approved['profile_archive']['pairs']==approved['profile_rollup']['pairs'],
          'Approved archive receipts disagree')
    works = approved['works']
    size = (works+SHARDS-1)//SHARDS
    jobs = [(work,target,f'work_decisions_{i:02}',WORK_COLUMNS,first,min(first+size-1,works))
            for i,first in enumerate(range(1,works+1,size))]
    jobs.append((profiles,target,'profile_institutions',PROFILE_COLUMNS,0,approved['profile_rollup']['pairs']))
    with ThreadPoolExecutor(max_workers=SHARDS) as pool:
        payloads = list(pool.map(pack_worker,jobs))
    save(root/'payload-manifest.json',dict(prepared_utc=now(),work_archive_sha256=approved['archive']['sha256'],
          profile_archive_sha256=approved['profile_archive']['sha256'],payloads=payloads))


if __name__=='__main__':
    os.umask(0o077)
    parser = argparse.ArgumentParser()
    parser.add_argument('--review',type=Path,default=ROOT)
    parser.add_argument('--root',type=Path,default=RUN)
    args = parser.parse_args()
    prepare(args.review,args.root)
