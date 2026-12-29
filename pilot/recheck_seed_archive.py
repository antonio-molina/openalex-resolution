"""Archive exact recheck outcomes with capped parallel BigQuery table reads."""
from concurrent.futures import ThreadPoolExecutor
import csv
import gzip
import hashlib
import io
import json
import os

from .extract import REGION, bq, check
from .full_export import temporary_table
from .publish_2026 import digest, read, show
from .recheck_seed_affiliation import ROOT
from .scope_reconciliation import save

PAGE=384
WORKERS=10


def archive(root=ROOT, *, stage='22archive_temp', audit_stage='23archive_check', positions=None, approved=None,
            page_size=PAGE, record_counter=None, archive_name='archive'):
    folder=root/archive_name
    folder.mkdir(mode=0o700,exist_ok=True)
    stats={k:int(v or 0) for k,v in read(root/'results'/f'{audit_stage}.json')[0].items()}
    if positions is None or approved is None:
        review=read(root/'summary.json')
        positions,approved=review['evaluated'],review['draft']['proposed']
    check(stats['positions']==positions and stats['approved']==approved,
          'The packed archive failed full-corpus decision parity')
    job=read(root/'results'/f'{stage}.json')['job']
    table=temporary_table(job)
    source=show(table)
    check(int(source['numRows'])==stats['buckets'] and source['location']==REGION,'Unexpected export source')
    save(folder/'inputs.json',dict(job=job,table=table,etag=source['etag'],buckets=stats['buckets'],
                                  expiration_ms=int(source['expirationTime'])))
    csv.field_size_limit(32*2**20)

    def download(offset):
        filename=f'part-{offset:05d}.jsonl.gz'
        output=folder/filename
        receipt=folder/f'part-{offset:05d}.json'
        expected=min(page_size,stats['buckets']-offset)
        if receipt.exists():
            prior=read(receipt)
            check(prior['job']==job and len(prior['buckets'])==expected
                  and digest(output)==prior['sha256'],'Archived part differs from its receipt')
            return prior
        for _ in range(3):
            response=bq('--format=csv','head','--table','--start_row='+str(offset),'--max_rows='+str(expected),table)
            if response.returncode==0:
                rows=csv.reader(io.StringIO(response.stdout))
                check(next(rows,None)==['bucket','positions','approved','payload'],'Unexpected archive field order')
                data=list(rows)
                if len(data)==expected:
                    break
        else:
            raise RuntimeError(f'BigQuery page failed or truncated at offset {offset}')
        partial=output.with_suffix('.partial')
        hashes=[0]*4
        buckets=[]
        positions=approved=0
        with partial.open('wb') as stream, gzip.GzipFile(filename='',mode='wb',fileobj=stream,
                                                       compresslevel=2,mtime=0) as compressed:
            for bucket,n,a,payload in data:
                check(payload.startswith('[') and payload.endswith(']'),'Invalid packed bucket')
                b,n,a=map(int,(bucket,n,a))
                decoded=json.loads(payload)
                if record_counter is None:
                    check(len(decoded)==n and sum(len(r)==17 for r in decoded)==a
                          and all(len(r) in (6,17) for r in decoded),'Invalid packed decision shape')
                else:
                    check(record_counter(decoded)==n==a,'Invalid packed decision shape or membership count')
                raw=payload.encode()
                signature=hashlib.sha256(raw).hexdigest()
                for i in range(4):
                    hashes[i]^=int(signature[i*15:(i+1)*15],16)
                compressed.write(f'{{"bucket":{b},"positions":{n},"approved":{a},"records":'.encode()+raw+b'}\n')
                buckets.append(b)
                positions+=n
                approved+=a
        partial.replace(output)
        result=dict(job=job,path=filename,sha256=digest(output),buckets=buckets,positions=positions,approved=approved,
                    hashes=hashes,bytes=output.stat().st_size)
        save(receipt,result)
        return result

    offsets=list(range(0,stats['buckets'],page_size))
    parts=[]
    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        for i in range(0,len(offsets),WORKERS):
            parts.extend(pool.map(download,offsets[i:i+WORKERS]))
            print(f'Archived {sum(len(part["buckets"]) for part in parts):,} of {stats["buckets"]:,} buckets',flush=True)
    all_buckets=[b for part in parts for b in part['buckets']]
    actual_hash=[0]*4
    for part in parts:
        for i,val in enumerate(part['hashes']):
            actual_hash[i]^=val
    check(len(set(all_buckets))==len(all_buckets)==stats['buckets']
          and stats['positions']==sum(p['positions'] for p in parts)
          and stats['approved']==sum(p['approved'] for p in parts)
          and actual_hash==[stats[f'h{i+1}'] for i in range(4)]
          and show(table)['etag']==source['etag'],'Local archive failed full-manifest parity')
    manifest=dict(job=job,method='BigQuery tabledata reads',bytes=sum(x['bytes'] for x in parts),**stats,
                  parts=[{k:p[k] for k in ('path','sha256','positions','approved','bytes')} for p in parts])
    save(folder/'manifest.json',manifest)
    print(f'Archived and verified {stats["positions"]:,} exact decisions',flush=True)


if __name__=='__main__':
    os.umask(0o077)
    archive()
