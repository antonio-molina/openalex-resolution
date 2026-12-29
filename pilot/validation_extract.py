"""Append supplemental evidence for a fixed live pilot session. Never rerun sampling."""
import argparse
import csv
import json
import os
from pathlib import Path
from .budget import CUMULATIVE_LIMIT_USD
from .extract import bq, check, run, HEADER, PROJECT, REGION


def supplement(pilot, root, prior):
    check(0<=prior<CUMULATIVE_LIMIT_USD-4 and pilot!=root,'Invalid scope')
    (root/'results').mkdir(parents=True,exist_ok=True)
    ledger = root/'cost-ledger.csv'
    if not ledger.exists():
        ledger.write_text(HEADER+'\n')
    with (pilot/'cost-ledger.csv').open() as f:
        job = next(row['job'] for row in csv.DictReader(f)
                   if row['purpose']=='19focus_temp' and row['status']=='done')
    job_result = bq('show','-j',job)
    if job_result.returncode:
        reason = job_result.stderr if job_result.stderr else job_result.stdout
        raise RuntimeError(f'Could not look up the pilot session: {reason.strip()}')
    info = json.loads(job_result.stdout)
    check(info['jobReference']['projectId']==PROJECT and info['jobReference']['location']==REGION,'Wrong job')
    expected = json.loads((pilot/'results/01metadata.json').read_text())
    handle = root/'.session'
    with handle.open('x') as out:
        out.write(info['statistics']['sessionInfo']['sessionId'])
    try:
        for path in sorted(Path(__file__).with_name('validation_sql').glob('*.sql')):
            dest = root/'results'/(path.stem+'.json')
            if not dest.exists():
                run(root,prior,path)
            if path.stem.endswith('metadata'):
                check(json.loads(dest.read_text())==expected,'Source metadata changed')
    finally:
        handle.unlink()


if __name__=='__main__':
    os.umask(0o077)
    parser = argparse.ArgumentParser()
    parser.add_argument('pilot',type=Path)
    parser.add_argument('root',type=Path)
    parser.add_argument('--prior',type=float,required=True)
    args = parser.parse_args()
    supplement(args.pilot,args.root,args.prior)
