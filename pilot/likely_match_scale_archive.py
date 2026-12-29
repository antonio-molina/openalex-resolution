"""Archive exact route witnesses and held-byline splits without query jobs."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import gzip
import json
import os
import time

from .extract import REGION, bq, check
from .likely_match_scale import ROOT
from .profile_equilibrium import ref_of
from .publish_2026 import digest, parse, read, show
from .scope_reconciliation import save


def archive(stage,name,expected=None,*,root=ROOT):
    ref=ref_of(root,stage).replace('.',':',1)
    metadata=show(ref)
    check(metadata['type']=='TABLE' and metadata['location']==REGION,'Unexpected route proof table')
    n=int(metadata['numRows'])
    if expected is not None:
        check(n==expected,'Transport row count differs from the accepted draft')
    output=root/f'{name}.jsonl.gz'
    receipt=root/f'{name}-archive.json'
    if receipt.exists():
        verified=read(receipt)
        check(verified['sha256']==digest(output) and n==verified['rows'],'The local route archive changed')
        return
    page=20000

    def fetch(offset,count):
        for attempt in range(3):
            result=bq('head','--table',f'--start_row={offset}',f'--max_rows={count}',ref)
            if not result.returncode:
                return parse(result)
            if attempt<2:
                time.sleep(2**attempt)
        raise RuntimeError(f'The authenticated table reader failed at row {offset}')

    def batch(offset):
        needed=min(page,n-offset)
        received=[]
        while len(received)<needed:
            more=fetch(offset+len(received),needed-len(received))
            check(0<len(more)<=needed-len(received),'The table-data response omitted part of a page')
            received.extend(more)
        return received

    temporary=root/f'{name}.working.gz'
    checkpoint_path=root/f'{name}.checkpoint.json'
    signature=dict(table=ref,etag=metadata['etag'],expected=n)
    checkpoint=read(checkpoint_path) if checkpoint_path.exists() else dict(signature=signature,rows=0,bytes=0,rules={})
    check(checkpoint['signature']==signature,'The temporary transport changed since the previous export attempt')
    rows=checkpoint['rows']
    rule_counts=Counter(checkpoint['rules'])
    if output.exists() and not temporary.exists() and rows==n and (not n or output.stat().st_size==checkpoint['bytes']):
        save(receipt,dict(table=ref,rows=n,bytes=output.stat().st_size,sha256=digest(output),
            rule_counts=dict(rule_counts),exact_timestamp_encoding='integer UTC microseconds from UNIX_MICROS',
            billed_query_jobs=0))
        return
    with temporary.open('ab') as raw, ThreadPoolExecutor(max_workers=12) as pool:
        check(raw.tell()>=checkpoint['bytes'],'The partial archive is shorter than its checkpoint')
        raw.truncate(checkpoint['bytes'])
        raw.seek(0,os.SEEK_END)
        while rows<n:
            end=min(n,rows+500000)
            with gzip.GzipFile(fileobj=raw,mode='wb',compresslevel=3) as stream:
                for chunk in pool.map(batch,range(rows,end,page),buffersize=24):
                    for row in chunk:
                        line=json.dumps(row,separators=(',',':'),ensure_ascii=False)+'\n'
                        stream.write(line.encode('utf-8'))
                        if 'rule' in row:
                            rule_counts[row['rule']]+=1
                    rows+=len(chunk)
            check(rows==end,'The archived checkpoint ended at the wrong row')
            raw.flush()
            os.fsync(raw.fileno())
            pending=checkpoint_path.with_suffix('.next')
            pending.write_text(json.dumps(dict(signature=signature,rows=rows,bytes=raw.tell(),rules=rule_counts)))
            pending.replace(checkpoint_path)
            print(f'{name}: archived {rows:,} / {n:,}',flush=True)
        if not rows:
            with gzip.GzipFile(fileobj=raw,mode='wb',compresslevel=3):
                pass
    check(rows==n,'Incomplete proof archive')
    temporary.replace(output)
    save(receipt,dict(table=ref,rows=rows,bytes=output.stat().st_size,sha256=digest(output),rule_counts=dict(rule_counts),
                      exact_timestamp_encoding='integer UTC microseconds from UNIX_MICROS',billed_query_jobs=0))
    print(f'{name}: verified {rows:,} rows',flush=True)


def main():
    os.umask(0o077)
    split=read(ROOT/'results/48explanations.json')[0]
    routes=read(ROOT/'results/62route_audit.json')[0]
    witnesses=read(ROOT/'results/65witness_membership.json')[0]
    n=int(routes['nodes'])
    check(n==int(witnesses['route_witnesses']) and int(witnesses['invalid'])==0 and
          int(routes['invalid_witness'])==0,'The route transport failed its exact-witness audit')
    archive('61split_transport_temp','held-bylines-detached',int(split['incompatible_held_bylines_split']))
    archive('60transport_temp','profile-route-draft',n)
    rules={
        'input':'openalex_resolution_sept26_equilibrium_2014_2026_v1',
        'apply':'Map detached bylines by exact work/version/offset, then load the profile route for the resulting node.',
        'holds':'Convert retained grouped-on-hold positions to grouped. The exact detached exceptions use their recorded final state.',
        'retained_byline_explanations':'Retain the prior final explanation unless the node merged or an active hold was lifted.',
        'redirects':'Append the routes with retires_published_ref=true and resolve existing redirect destinations through those routes.',
        'no_new_assignments_outside_scope':True,
    }
    save(ROOT/'replay-contract.json',rules)


if __name__=='__main__':
    main()
