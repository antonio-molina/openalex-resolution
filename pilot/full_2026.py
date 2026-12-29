"""Run the full 2026 pilot with budgeted jobs and temporary BigQuery outputs."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess

from .budget import CUMULATIVE_LIMIT_USD
from .extract import HEADER, PROJECT, REGION, SOURCE, bq, check, run
from .sizes import collect

SQL = Path(__file__).with_name('full_sql')


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser()
    parser.add_argument('run_id')
    parser.add_argument('--prior',type=float,required=True)
    parser.add_argument('--start',type=int,default=1)
    parser.add_argument('--end',type=int,default=99)
    parser.add_argument('--sizes',action='store_true')
    args = parser.parse_args()
    check(re.fullmatch(r'pilot-full-[a-z0-9-]+',args.run_id) and 0<=args.prior<CUMULATIVE_LIMIT_USD-4,'Invalid run or costs')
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
    pin = dict(project=PROJECT,region=REGION,source=SOURCE,prior=args.prior)
    settings = root/'settings.json'
    if settings.exists():
        check(json.loads(settings.read_text())==pin,'Run settings changed')
    else:
        settings.write_text(json.dumps(pin,indent=2))
    ledger = root/'cost-ledger.csv'
    if not ledger.exists():
        ledger.write_text(HEADER+'\n')
    stages = list(SQL.glob('*.sql'))
    prior_holds = root/'36prior_holds.sql'
    reconciled = root/'36prior_holds_reconciled.sql'
    if reconciled.exists():
        stages.append(reconciled)
    elif prior_holds.exists():
        stages.append(prior_holds)
    for path in sorted(stages,key=lambda p:p.name):
        if args.start<=int(path.name[:2])<=args.end:
            run(root,args.prior,path)
            if path.stem in ('23version_check','28integrity','38export_check','39metadata','36prior_holds','36prior_holds_reconciled'):
                data = json.loads((root/'results'/f'{path.stem}.json').read_text())
                if path.stem in ('23version_check','38export_check'):
                    check(int(data[0]['errors'])==0,'Version or export mismatch')
                elif path.stem=='28integrity':
                    check(all(int(data[0][field])==0 for field in
                              ('invalid_occurrences','invalid_groups','duplicate_work_groups')),'Assignment check failed')
                elif path.stem.startswith('36prior_holds'):
                    check(len(data)==4 and all(int(x['endpoints'])==int(x['distinct_proposals'])
                          ==int(x['distinct_valid_accounts'])==2 for x in data),'Prior hold changed')
                else:
                    check(data==json.loads((root/'results/01metadata.json').read_text()),'Source metadata changed')
        elif int(path.name[:2])<args.start:
            check((root/'results'/f'{path.stem}.json').exists(),f'Missing stage {path.stem}')


if __name__=='__main__':
    main()
