"""Pack the verified 2025 archive and all reviewed-anchor flags for release."""
import argparse
from collections import defaultdict
import json
import os
from pathlib import Path

from .extract import check
from .full_export import CROSS_YEAR_STATUSES
from .publish_2026 import digest, now, read
from .publish_payload import pack_works, sha


def accumulate(shard_counts, fields, key):
    sig = sha('|'.join(map(str, fields)))
    row = shard_counts[sha(key)[:2]]
    row['n'] += 1
    for i in range(4):
        row[f'h{i+1}'] ^= int(sig[i*15:i*15+15],16)


def prepare(source, root):
    root.mkdir(exist_ok=True,parents=True)
    target = root/'payload'
    target.mkdir(exist_ok=True)
    receipt = read(source/'archive-receipt.json')
    audit = read(source/'audit.json')
    archive = source/'review.sqlite3'
    check(digest(archive)==receipt['sha256'],'Reviewed archive changed')
    check(audit['verified_local_archive'] and audit['works']==receipt['works']
          and audit['statuses']==receipt['statuses'],'Archive audit mismatch')
    checksum = pack_works(archive,target/'work_versions.json.gz',receipt,audit,CROSS_YEAR_STATUSES,'PX')
    flags_source = source/'anchor_review.jsonl'
    flags_receipt = read(source/'anchor-review-receipt.json')
    check(digest(flags_source)==flags_receipt['sha256'],'Reviewed anchor flags changed')
    flags = defaultdict(lambda:dict(n=0,h1=0,h2=0,h3=0,h4=0))
    refs = set()
    with flags_source.open() as inp, (target/'anchor_review.jsonl').open('w') as out:
        for line in inp:
            src = json.loads(line)
            ref = src['published_ref']
            check(ref.isascii() and len(ref)==64 and ref not in refs,'Duplicate or invalid anchor ref')
            refs.add(ref)
            row = dict(published_ref=ref,
                **{k:int(src[k]) for k in ('n_2026','earlier_positions','accepted_2025','distinct_full_names','missing_names')},
                **{k:src[k] is True or src[k]=='true'
                   for k in ('name_or_work_conflict','cross_year_doi','repeated_work')})
            check(row['accepted_2025']==0 and (row['name_or_work_conflict'] or row['cross_year_doi']),
                  'Flagged anchor accepted a match')
            fields = ('published_ref','n_2026','earlier_positions','accepted_2025','distinct_full_names','missing_names',
                      'name_or_work_conflict','cross_year_doi','repeated_work')
            accumulate(flags,[str(row[k]).lower() if isinstance(row[k],bool) else row[k] for k in fields],ref)
            out.write(json.dumps(row,separators=(',',':'))+'\n')
    check(len(refs)==flags_receipt['rows']==audit['anchor_impact']['anchors_flagged_for_review'],
          'Missing reviewed anchor flag')
    (root/'expected-shards.json').write_text(json.dumps(checksum,sort_keys=True,indent=2))
    (root/'expected-anchor-shards.json').write_text(json.dumps(flags,sort_keys=True,indent=2))
    raw = next(x for x in read(source/'results/39metadata.json') if x['table_id']=='works_raw')
    (root/'expected-source.json').write_text(json.dumps(raw,indent=2))
    (root/'expected-anchor.json').write_text(json.dumps(read(source/'results/39release.json'),indent=2))
    files = {f.name:dict(bytes=f.stat().st_size,sha256=digest(f)) for f in target.iterdir()}
    (root/'payload-manifest.json').write_text(json.dumps(dict(prepared_utc=now(),
        source_archive_sha256=receipt['sha256'],works=receipt['works'],positions=receipt['positions'],
        anchor_flags=len(refs),files=files),indent=2))
    print({k:v['bytes'] for k,v in files.items()},flush=True)


if __name__=='__main__':
    os.umask(0o077)
    parser=argparse.ArgumentParser()
    parser.add_argument('source',type=Path)
    parser.add_argument('root',type=Path)
    args=parser.parse_args()
    prepare(args.source,args.root)
