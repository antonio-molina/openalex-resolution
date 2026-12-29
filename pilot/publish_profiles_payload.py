"""Pack the approved group profiles for loading and retain their review fingerprints."""
import argparse
from collections import defaultdict
import gzip
import json
import os
from pathlib import Path
import sqlite3

from .extract import check
from .profile_bundle import BUNDLE, PROFILE_COLUMNS, readonly
from .consolidate_profiles import ROOT, result
from .publish_2025 import save
from .publish_2026 import digest, now, read
from .publish_payload import sha

DEST = 'openalex_resolution_sept26_profiles_2014_2026_v1'
RUN = Path('reports/publish-profiles-2014-2026-v1')
PROFILE_SCHEMA = [(name,'INTEGER' if 4<=i<12 else 'STRING') for i,name in enumerate(PROFILE_COLUMNS)]


def prepare(review, root):
    root.mkdir(exist_ok=True,parents=True)
    target = root/'payload'
    target.mkdir(exist_ok=True)
    approved = read(review/'audit.json')
    receipt = approved['review_catalog']
    archive = review/BUNDLE
    check(receipt['path']==BUNDLE and archive.stat().st_size==receipt['bytes']
          and digest(archive)==receipt['sha256'],'Approved review archive changed')
    expected = {r['shard']:{k:int(v) for k,v in r.items() if k!='shard'} for r in result(review,'28profile_shards')}
    shards = defaultdict(lambda:dict(n=0,h1=0,h2=0,h3=0,h4=0))
    packed = target/'group_profiles.json.gz'
    with sqlite3.connect(readonly(archive),uri=True) as db, gzip.open(packed,'wt',compresslevel=4,encoding='utf-8') as out:
        for values in db.execute('SELECT '+','.join(PROFILE_COLUMNS)+' FROM group_profiles'):
            ref = values[0]
            key = shards[ref[:2]]
            key['n'] += 1
            sig = sha('|'.join(map(str,values)))
            for i in range(4):
                key[f'h{i+1}'] ^= int(sig[i*15:i*15+15],16)
            out.write(json.dumps(dict(zip(PROFILE_COLUMNS,values,strict=True)),ensure_ascii=False,
                                 separators=(',',':'))+'\n')
    check(dict(shards)==expected and sum(r['n'] for r in shards.values())==approved['grouped_profiles'],
          'Group profile values differ from the approved review')
    check(packed.stat().st_size<=4_000_000_000,'Compressed payload exceeds the BigQuery file limit')
    save(root/'payload-manifest.json',dict(prepared_utc=now(),source_catalog_sha256=receipt['sha256'],
         rows=approved['grouped_profiles'],file=packed.name,bytes=packed.stat().st_size,sha256=digest(packed)))
    print(f"Prepared {approved['grouped_profiles']:,} group profiles ({packed.stat().st_size:,} bytes).",flush=True)


if __name__=='__main__':
    os.umask(0o077)
    parser = argparse.ArgumentParser()
    parser.add_argument('--review',type=Path,default=ROOT)
    parser.add_argument('--root',type=Path,default=RUN)
    args = parser.parse_args()
    prepare(args.review,args.root)
