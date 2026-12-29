"""Archive the completed subgroup plan through read-only BigQuery table reads."""
from concurrent.futures import ThreadPoolExecutor
import gzip
import json
from pathlib import Path

from .extract import REGION, bq, check
from .full_export import temporary_table
from .publish_2026 import digest, parse, read, show
from .scope_reconciliation import save

ROOT=Path('reports/profile-subgroups-2014-2026-01')


def main():
    receipt=ROOT/'draft-archive.json'
    final=ROOT/'subgroup-draft.jsonl.gz'
    if receipt.exists():
        check(digest(final)==read(receipt)['sha256'],'Archived plan changed')
        return
    summary=read(ROOT/'results/19summary.json')[0]
    table=temporary_table(read(ROOT/'results/22draft_temp.json')['job'])
    obj=show(table)
    n=int(obj['numRows'])
    check(obj['location']==REGION and n==int(summary['subgroups']),'Draft table differs from the corpus audit')
    page=6000

    def read_page(start):
        count=min(page,n-start)
        rows=[]
        while len(rows)<count:
            response=bq('head','--table',f'--start_row={start+len(rows)}',f'--max_rows={count-len(rows)}',table)
            data=parse(response)
            check(0<len(data)<=count-len(rows),'Draft page is incomplete')
            rows.extend(data)
        return rows

    counts={'subgroups':0,'participating_profiles':0,'participating_bylines':0,
            'attachments':0,'attached_profiles':0,'attached_bylines':0}
    partial=ROOT/'subgroup-draft.partial.gz'
    with gzip.open(partial,'wt',encoding='utf-8',compresslevel=3) as out, ThreadPoolExecutor(max_workers=8) as pool:
        for batch in pool.map(read_page,range(0,n,page),buffersize=16):
            for row in batch:
                pro=int(row['source_profiles'])
                bylines=int(row['bylines'])
                check(pro==len(row['previous_refs']) and row['provisional_survivor'] in row['previous_refs']
                      and len(row['source_witnesses'])==2
                      and row['source_witnesses'][0]['paper']!=row['source_witnesses'][1]['paper'],
                      'Invalid source membership or independent witness')
                counts['subgroups']+=1
                counts['participating_profiles']+=pro
                counts['participating_bylines']+=bylines
                if row.get('established_ref'):
                    a=row['established_witnesses']
                    check(len(a)==2 and a[0]['paper']!=a[1]['paper'],'Invalid anchor witness evidence')
                    counts['attachments']+=1
                    counts['attached_profiles']+=pro
                    counts['attached_bylines']+=bylines
                out.write(json.dumps(row,separators=(',',':'),ensure_ascii=False)+'\n')
            if counts['subgroups']%120000==0:
                print(f"{counts['subgroups']:,} of {n:,} route rows archived",flush=True)
    check(counts=={k:int(summary[k] or 0) for k in counts},'Archived route totals differ from the corpus audit')
    partial.replace(final)
    save(receipt,dict(table=table,rows=n,counts=counts,bytes=final.stat().st_size,sha256=digest(final),query_jobs=0))
    print(counts)


if __name__=='__main__':
    main()
