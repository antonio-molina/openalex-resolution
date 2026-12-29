"""Run a 2025-to-2026 match with budgeted BigQuery session jobs."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess

from .budget import CUMULATIVE_LIMIT_USD
from .extract import HEADER, PROJECT, REGION, SOURCE, bq, check, run
from .sizes import collect

SQL = Path(__file__).with_name('year_sql')


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser()
    parser.add_argument('run_id')
    parser.add_argument('--prior',type=float,required=True)
    parser.add_argument('--start',type=int,default=1)
    parser.add_argument('--end',type=int,default=99)
    parser.add_argument('--sizes',action='store_true')
    args = parser.parse_args()
    check(re.fullmatch(r'pilot-match-[a-z0-9-]+',args.run_id) and 0<=args.prior<CUMULATIVE_LIMIT_USD-4,'Invalid run or costs')
    root = Path('reports')/args.run_id
    if args.sizes:
        collect(root)
        return
    account = subprocess.check_output(['gcloud','auth','list','--filter=status:ACTIVE',
                                       '--format=value(account)'],text=True).strip()
    check(bool(account) and subprocess.check_output(['gcloud','config','get-value','project'],
                                                     text=True).strip()==PROJECT,'Unexpected active configuration')
    desc = bq('show',f'{PROJECT}:{SOURCE}')
    check(desc.returncode==0,'Cloud metadata unavailable')
    info = json.loads(desc.stdout)
    check(info['datasetReference']=={'projectId':PROJECT,'datasetId':SOURCE}
          and info['location']==REGION,'Unexpected cloud source')
    (root/'results').mkdir(exist_ok=True,parents=True)
    release = 'openalex_resolution_sept26_2026_v1'
    published = bq('show',f'{PROJECT}:{release}')
    check(published.returncode==0 and json.loads(published.stdout)['location']==REGION,'Wrong release location')
    pin = dict(project=PROJECT,region=REGION,source=SOURCE,prior=args.prior,release=release)
    settings = root/'settings.json'
    if settings.exists():
        check(json.loads(settings.read_text())==pin,'Run settings changed')
    else:
        settings.write_text(json.dumps(pin,indent=2))
    ledger = root/'cost-ledger.csv'
    if not ledger.exists():
        ledger.write_text(HEADER+'\n')
    stages = list(SQL.glob('*.sql'))
    for path in sorted(stages,key=lambda p:p.name):
        if args.start<=int(path.name[:2])<=args.end:
            run(root,args.prior,path)
            if path.stem=='20prior_reconciled':
                a = json.loads((root/'results/20prior_reconciled.json').read_text())[0]
                expected = dict(works=4394956,positions=21155284,grouped_positions=2102677,valid_positions=6026488,
                                valid_grouped_positions=2102677,groups_valid=692241,source_rows=4394956,
                                distinct_source_keys=4394956,work_overlap=0,key_errors=0,missing_refs=0,ref_errors=0)
                check(all(int(a[k])==v for k,v in expected.items()),'Published anchor keys or membership changed')
            if path.stem=='39release':
                check((root/'results/39release.json').read_text()==(root/'results/02release.json').read_text(),
                      'Published release changed during matching')
            if path.stem=='02release':
                entry = json.loads((root/'results/02release.json').read_text())
                first = json.loads((root/'results/01metadata.json').read_text())
                raw = next(t for t in first if t['table_id']=='works_raw')
                check(len(entry)==1 and entry[0]['state']=='validated'
                      and entry[0]['release_id']==release and entry[0]['source_modified_ms']==raw['last_modified_time']
                      and int(entry[0]['works'])==4394956 and int(entry[0]['authorships'])==21155284
                      and int(entry[0]['proposed_groups'])==692241,'Published anchor differs from verified release')
            if path.stem in ('23version_check','28integrity','38export_check','39metadata'):
                data = json.loads((root/'results'/f'{path.stem}.json').read_text())
                if path.stem in ('23version_check','38export_check'):
                    check(int(data[0]['errors'])==0,'Version or export mismatch')
                elif path.stem=='28integrity':
                    check(all(int(data[0][field])==0 for field in
                              ('invalid_occurrences','invalid_groups','duplicate_work_groups')),'Assignment check failed')
                else:
                    check(data==json.loads((root/'results/01metadata.json').read_text()),'Source metadata changed')
        elif int(path.name[:2])<args.start:
            check((root/'results'/f'{path.stem}.json').exists(),f'Missing stage {path.stem}')


if __name__=='__main__':
    main()
