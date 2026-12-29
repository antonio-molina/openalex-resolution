"""Preserve private route proofs from each completed working round."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import gzip
import json
from pathlib import Path
import subprocess
import time
from urllib.error import URLError
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen

from .extract import REGION, check
from .profile_equilibrium import ROOT, ref_of, round_path
from .publish_2026 import digest, read, show
from .scope_reconciliation import save

DRAFTS=dict(subgroup='22draft_temp',direct='17direct_draft_temp',
            orcid='17account_draft_temp',established='17est_draft_temp',cross_provisional='17cross_provisional_draft_temp')


def typed_row(fields, raw):
    def scalar(field, value):
        if value is None:
            return None
        if field['type']=='RECORD':
            return typed_row(field['fields'],value)
        if field['type']=='TIMESTAMP':
            epoch=datetime(1970,1,1,tzinfo=timezone.utc)
            return (epoch+timedelta(microseconds=int(value))).isoformat(timespec='microseconds').replace('+00:00','Z')
        if field['type']=='BOOLEAN':
            return value=='true' or value is True
        return value

    return {f['name']:([scalar(f,v['v']) for v in item['v'] or []] if f.get('mode')=='REPEATED'
                       else scalar(f,item['v']))
            for f,item in zip(fields,raw['f'],strict=True)}


def table_pages(ref,fields):
    project,rest=ref.split(':',1)
    dataset,table=rest.split('.',1)
    prefix=(f'https://bigquery.googleapis.com/bigquery/v2/projects/{quote(project)}/datasets/'
            f'{quote(dataset)}/tables/{quote(table)}/data')
    token=subprocess.check_output(['gcloud','auth','print-access-token','--quiet'],text=True).strip()

    def get(offset,count):
        url=prefix+'?'+urlencode({'startIndex':offset,'maxResults':count,'formatOptions.useInt64Timestamp':'true'})
        for attempt in range(3):
            try:
                request=Request(url,headers={'Authorization':'Bearer '+token})
                with urlopen(request,timeout=45) as response:
                    data=json.load(response)
                return [typed_row(fields,row) for row in data.get('rows',[])]
            except (URLError,TimeoutError):
                if attempt==2:
                    raise
                time.sleep(2**attempt)
        raise RuntimeError('No result page returned')

    return get


def archive(root: Path):
    snapshot=read(root/'snapshot.json')
    receipt=root/'draft-archive.json'
    if receipt.exists():
        previous=read(receipt)
        if previous.get('exact_timestamp_encoding') or snapshot['method'] in {'subgroup','orcid'} or not previous.get('rows'):
            return
        if not (root/'draft-archive-original-export.json').exists():
            receipt.replace(root/'draft-archive-original-export.json')
    if not snapshot['removed_profiles']:
        save(receipt,dict(rows=0,accepted_routes=0,reason='no_routes'))
        return
    ref=ref_of(root,DRAFTS[snapshot['method']]).replace('.',':',1)
    warehouse=show(ref)
    check(warehouse['type']=='TABLE' and warehouse['location']==REGION,'Unexpected proof output table')
    n=int(warehouse['numRows'])
    page=5500
    get=table_pages(ref,warehouse['schema']['fields'])

    def fetch(offset):
        expected=min(page,n-offset)
        data=[]
        while len(data)<expected:
            fragment=get(offset+len(data),expected-len(data))
            check(0<len(fragment)<=expected-len(data),'Missing page from temporary proof table')
            data.extend(fragment)
        return data

    path=root/'draft.jsonl.gz'
    partial=root/'draft.partial.gz'
    rows=routes=0
    with gzip.open(partial,'wt',encoding='utf-8',compresslevel=3) as out, ThreadPoolExecutor(max_workers=8) as pool:
        for batch in pool.map(fetch,range(0,n,page),buffersize=16):
            for row in batch:
                if snapshot['method'] in {'subgroup','cross_provisional'}:
                    routes+=len(row['previous_refs'])-(0 if row.get('established_ref') else 1)
                elif snapshot['method']=='orcid':
                    routes+=1
                else:
                    routes+=int(row['accepted'] is True or row['accepted']=='true')
                out.write(json.dumps(row,separators=(',',':'),ensure_ascii=False)+'\n')
                rows+=1
    check(rows==n and routes==snapshot['removed_profiles'],'Archived route proofs differ from the approved working snapshot')
    partial.replace(path)
    save(receipt,dict(table=ref,rows=rows,accepted_routes=routes,bytes=path.stat().st_size,sha256=digest(path),
                      query_jobs=0,exact_timestamp_encoding='integer microseconds from BigQuery table-data API'))
    print(f'Archived round {snapshot["round"]}: {rows:,} decisions and {routes:,} applied routes',flush=True)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--follow',action='store_true')
    args=parser.parse_args()
    number=1
    while True:
        root=round_path(number)
        if (root/'snapshot.json').exists():
            archive(root)
            number+=1
        elif (ROOT/'stop.json').exists() or not args.follow:
            return
        else:
            time.sleep(20)


if __name__=='__main__':
    main()
