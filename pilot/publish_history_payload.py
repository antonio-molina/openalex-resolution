"""Pack the approved historical work and hold archives for BigQuery."""
import argparse
from collections import defaultdict
import json
import os
from pathlib import Path
import re

from .extract import check
from .full_export import HISTORY_STATUSES
from .history_holds import FLAGS
from .publish_2025 import save
from .publish_2025_payload import accumulate
from .publish_2026 import digest, now, read
from .publish_payload import pack_works

ANCHOR_NUMBERS = ('origin_year','members_2025','members_2026','older_positions',
                  'distinct_full_names','missing_names','accepted_positions')
ANCHOR_FLAGS = ('repeated_work',*FLAGS)


def prepare(source, root):
    root.mkdir(exist_ok=True,parents=True)
    target = root/'payload'
    target.mkdir(exist_ok=True)
    receipt = read(source/'archive-receipt.json')
    audit = read(source/'audit.json')
    archive = source/'review.sqlite3'
    check(audit['verified_local_archive'] and digest(archive)==receipt['sha256']
          and audit['works']==receipt['works'] and audit['statuses']==receipt['statuses'],
          'Approved archive or audit changed')
    packed = target/'work_versions.json.gz'
    checksum = pack_works(archive,packed,receipt,audit,HISTORY_STATUSES,'PWX')
    check(packed.stat().st_size<=4_000_000_000,'Compressed payload exceeds the BigQuery file limit')
    save(root/'expected-shards.json',checksum)
    flags = defaultdict(lambda:dict(n=0,h1=0,h2=0,h3=0,h4=0))
    refs = set()
    reviewed_flags = source/'anchor_review.jsonl'
    flags_receipt = read(source/'anchor-review-receipt.json')
    check(digest(reviewed_flags)==flags_receipt['sha256'] and flags_receipt['by_year']==audit['anchor_holds'],
          'Approved hold evidence changed')
    with reviewed_flags.open() as inp, (target/'anchor_review.jsonl').open('w') as out:
        for line in inp:
            raw = json.loads(line)
            ref = raw['published_ref']
            check(re.fullmatch(r'[0-9A-F]{64}',ref) and ref not in refs,'Duplicate or invalid held reference')
            refs.add(ref)
            check(all(type(raw[k]) is bool or raw[k] in ('true','false') for k in ANCHOR_FLAGS),
                  'Bad hold flag')
            row = dict(published_ref=ref,**{k:int(raw[k]) for k in ANCHOR_NUMBERS},
                       **{k:raw[k] is True or raw[k]=='true' for k in ANCHOR_FLAGS})
            check(row['origin_year'] in (2025,2026) and row['accepted_positions']==0
                  and any(row[k] for k in FLAGS),'Invalid hold decision')
            values = [str(x).lower() if isinstance(x,bool) else x for x in row.values()]
            accumulate(flags,values,ref)
            out.write(json.dumps(row,separators=(',',':'))+'\n')
    check(len(refs)==flags_receipt['rows']==sum(int(r['flagged_groups']) for r in audit['anchor_holds']),
          'Hold count differs from the approved run')
    save(root/'expected-anchor-shards.json',flags)
    save(root/'expected-source.json',next(x for x in read(source/'results/39metadata.json') if x['table_id']=='works_raw'))
    save(root/'expected-releases.json',read(source/'results/39releases.json'))
    files = {f.name:dict(bytes=f.stat().st_size,sha256=digest(f))
             for f in (packed,target/'anchor_review.jsonl')}
    save(root/'payload-manifest.json',dict(prepared_utc=now(),source_archive_sha256=receipt['sha256'],
         reviewed_holds_sha256=flags_receipt['sha256'],works=receipt['works'],positions=receipt['positions'],
         anchor_flags=len(refs),files=files))
    print({k:v['bytes'] for k,v in files.items()},flush=True)


if __name__=='__main__':
    os.umask(0o077)
    parser = argparse.ArgumentParser()
    parser.add_argument('source',type=Path)
    parser.add_argument('root',type=Path)
    args = parser.parse_args()
    prepare(args.source,args.root)
