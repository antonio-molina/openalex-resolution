"""Read-only, byte-capped representative history extract from the pinned eligible snapshot."""
import argparse
import csv
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import subprocess

from .extract import GIB, HEADER, PROJECT, bq, check, run
from .institution_extract import IMPORTER, importer_where
from .publish_2026 import digest, read
from .rules_only_scale import RELEASE, SQL, pin
from .scope_reconciliation import save

BUDGET_SOURCE = Path('reports/adjudication-rich-history-validation-02/summary.json')
SAMPLE_SQL = Path(__file__).with_name('representative_history_sql')


def storage_receipt(root):
    with (root/'cost-ledger.csv').open() as stream:
        created = [r for r in csv.DictReader(stream)
                   if r['status']=='done' and r['purpose'].endswith('_temp')]

    def table(row):
        job = bq('show','-j',row['job'])
        check(job.returncode==0,'Unable to read temporary-table job metadata')
        target = json.loads(job.stdout)['statistics']['query']['ddlTargetTable']
        check(target['projectId']==PROJECT and target['datasetId'].startswith('_'),'Unexpected temporary table')
        meta = bq('show',f"{PROJECT}:{target['datasetId']}.{target['tableId']}")
        check(meta.returncode==0,'Unable to read temporary-table size')
        item = json.loads(meta.stdout)
        return row['purpose'],{k:item[k] for k in ('numRows','numBytes','creationTime','expirationTime')}

    with ThreadPoolExecutor(max_workers=5) as pool:
        sizes = dict(pool.map(table,created))
    cost = sum(int(t['numBytes'])/GIB*max(0,int(t['expirationTime'])-int(t['creationTime']))
               /(30*86400*1000)*0.10 for t in sizes.values())
    save(root/'temporary-storage.json',dict(tables=sizes,estimated_usd_through_expiry=cost))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory',type=Path)
    parser.add_argument('--end',type=int,default=99)
    parser.add_argument('--storage-only',action='store_true')
    args = parser.parse_args()
    os.umask(0o077)
    root = args.directory
    if args.storage_only:
        storage_receipt(root)
        return
    (root/'results').mkdir(mode=0o700,parents=True,exist_ok=True)
    local = root/'rules_only_sql'
    local.mkdir(exist_ok=True)
    ledger = root/'cost-ledger.csv'
    if not ledger.exists():
        ledger.write_text(HEADER+'\n')
    release = read(RELEASE/'release.json')['manifest']
    check(digest(IMPORTER)==release['importer_sha256'], 'Importer file changed since published replay')
    check(subprocess.check_output(['gcloud','config','get-value','project'],text=True).strip()==PROJECT
          and subprocess.check_output(['gcloud','auth','list','--filter=status:ACTIVE',
                                       '--format=value(account)'],text=True).strip(), 'Unexpected Cloud configuration')
    before = pin()
    save(root/'inputs-before.json',before)
    prior = read(BUDGET_SOURCE)['cumulative_estimated_usd']
    scope = local/'11work_scope_temp.sql'
    content = (SQL/'work_scope.template').read_text().replace('__IMPORTER_WHERE__',importer_where(IMPORTER))
    if scope.exists():
        check(scope.read_text()==content,'Pinned exact scope SQL changed')
    else:
        scope.write_text(content)
    shared = ('00release_manifest','10start','12work_check','13raw_core_temp','14raw_check',
              '15positions_temp','16accounts_temp','17profiles_temp','21profile_works_temp',
              '20targets_temp','22candidate_pairs_temp','24case_gate_temp','25candidate_set_temp')
    sources = [scope,*[SQL/f'{name}.sql' for name in shared],*SAMPLE_SQL.glob('*.sql')]
    for source in sorted(sources,key=lambda p:p.name):
        if int(source.name[:2])>args.end:
            break
        path = local/source.name
        if source!=path:
            if path.exists():
                check(path.read_bytes()==source.read_bytes(),f'Pinned SQL changed: {path.name}')
            else:
                path.write_bytes(source.read_bytes())
        key = path.stem
        receipt = root/'results'/f'{key}.json'
        if not receipt.exists():
            run(root,prior,path)
        else:
            with ledger.open() as stream:
                finished=[r for r in csv.DictReader(stream) if r['purpose']==key and r['status']=='done']
            check(finished and finished[-1]['sha256']==digest(path),f'Receipt SQL mismatch: {key}')
        if key=='00release_manifest':
            actual = read(receipt)
            check(len(actual)==1 and all(str(actual[0][k])==str(v) for k,v in release.items()
                  if k!='validated_at'),'Release marker changed')
        if key in ('12work_check','14raw_check'):
            r=read(receipt)[0]
            check(int(r['works'])==int(r.get('distinct_works',release['works']))==release['works']
                  and int(r['positions'])==release['authorships'] and not int(r['errors']),'Raw parity failed')
    if args.end>=99:
        check(pin()==before,'Pinned inputs changed during extraction')
        save(root/'inputs-after.json',before)


if __name__=='__main__':
    main()
