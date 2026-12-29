"""Generate bounded publication payloads and independent checksums from the reviewed archive."""
from collections import Counter, defaultdict
from datetime import datetime
import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path
import sqlite3

from .extract import check
from .full_export import STATUSES


def load(path):
    return json.loads(path.read_text())


def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


def pack_works(archive, file, receipt, audit, statuses=STATUSES, group_codes='P'):
    checksum = defaultdict(lambda:dict(works=0,positions=0,empty=0,h1=0,h2=0,h3=0,h4=0))
    counts = Counter()
    gaps = 0
    with sqlite3.connect(archive.resolve().as_uri()+'?mode=ro',uri=True) as db, gzip.open(file,'xt',compresslevel=4) as out:
        for work,ts,codes,refs in db.execute('SELECT id,version_utc,dispositions,refs FROM works'):
            check(bool(work and ts) and set(codes)<=statuses.keys() and len(refs)==32*sum(codes.count(code) for code in group_codes),
                  'Invalid publication row')
            text_refs = refs.hex()
            sig = sha('|'.join((work,ts,codes,text_refs)))
            shard = sha(work)[:2]
            group = checksum[shard]
            group['works'] += 1
            group['positions'] += len(codes)
            group['empty'] += not codes
            for i in range(4):
                group[f'h{i+1}'] ^= int(sig[i*15:i*15+15],16)
            counts.update(codes)
            gaps += not codes
            out.write(json.dumps(dict(work_id=work,source_updated_at=ts,dispositions=codes,
                                      group_refs_hex=text_refs),separators=(',',':'))+'\n')
        check({statuses[k]:n for k,n in counts.items()}==receipt['statuses'],'Disposition mismatch')
        check(sum(m['works'] for m in checksum.values())==receipt['works']
              and sum(counts.values())==receipt['positions'] and gaps==audit['empty_works'],'Payload counts mismatch')
    return checksum


def prepare(source, prior, root):
    root.mkdir(exist_ok=True,parents=True)
    target = root/'payload'
    target.mkdir(exist_ok=True)
    receipt = load(source/'archive-receipt.json')
    audit = load(source/'audit.json')
    archive = source/'review.sqlite3'
    with archive.open('rb') as f:
        check(hashlib.file_digest(f,'sha256').hexdigest()==receipt['sha256'],'Reviewed archive changed')
    check(audit['verified_local_archive'] and audit['works']==receipt['works']
          and audit['statuses']==receipt['statuses'],'Archive audit mismatch')
    checksum = pack_works(archive,target/'work_versions.json.gz',receipt,audit)
    with sqlite3.connect(archive.resolve().as_uri()+'?mode=ro',uri=True) as db:
        holds = load(prior/'approvals.json')['holds']
        check(len(holds)==4,'Unexpected hold list')
        with (target/'multiple_orcid_holds.jsonl').open('w') as fout:
            for hold in holds:
                for side in ('left','right'):
                    work,old_ts,idx = hold[side]
                    row = db.execute('SELECT version_utc,dispositions FROM works WHERE id=?',(work,)).fetchone()
                    check(row is not None and row[0][:19]==old_ts[:19].replace(' ','T')
                          and 0<=idx<len(row[1]),'Hold key not recovered')
                    fout.write(json.dumps(dict(case_id=hold['id'],side=side,work_id=work,
                          source_updated_at=row[0],author_offset=idx,review_status='hold_multiple_orcids'))+'\n')
    (root/'expected-shards.json').write_text(json.dumps(checksum,sort_keys=True,indent=2))
    source_metadata = load(source/'results'/'39metadata.json')
    info = next(x for x in source_metadata if x['table_id']=='works_raw')
    (root/'expected-source.json').write_text(json.dumps(info,indent=2))
    sizes = {}
    for p in target.iterdir():
        with p.open('rb') as f:
            sizes[p.name] = dict(bytes=p.stat().st_size,sha256=hashlib.file_digest(f,'sha256').hexdigest())
    (root/'payload-manifest.json').write_text(json.dumps(dict(prepared_utc=datetime.utcnow().isoformat(),
        source_archive_sha256=receipt['sha256'],works=receipt['works'],positions=receipt['positions'],
        files=sizes),indent=2))
    print({k:v['bytes'] for k,v in sizes.items()},flush=True)


if __name__=='__main__':
    os.umask(0o077)
    parser=argparse.ArgumentParser()
    parser.add_argument('source',type=Path)
    parser.add_argument('prior',type=Path)
    parser.add_argument('root',type=Path)
    args=parser.parse_args()
    prepare(args.source,args.prior,args.root)
