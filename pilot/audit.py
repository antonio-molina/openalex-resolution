"""Offline cost, lineage and proposal checks. No cloud calls."""
import argparse
import csv
import hashlib
import json
from pathlib import Path

from .budget import CUMULATIVE_LIMIT_USD
from .evidence import read_extract, require
from .resolve import process


def audit(root, prior):
    with (root/'cost-ledger.csv').open() as f:
        rows = list(csv.DictReader(f))
    jobs = {}
    total = 0
    for row in rows:
        path = Path(row['path'])
        if row['status']=='dry error':
            path = root/(row['purpose']+'.failed.sql')
        if not path.exists():
            path = Path(__file__).parent/'sql'/path.name
        require(hashlib.sha256(path.read_bytes()).hexdigest()==row['sha256'],'Changed query')
        if row['status']=='dry error':
            continue
        require(row['status'] in {'submitted','done','plan'},'Failed job')
        require(int(row['dry_bytes'])<=int(row['cap'])<=100*2**30,'Invalid plan')
        if row['status']=='submitted':
            require(row['job'] not in jobs,'Duplicate job')
            jobs[row['job']] = None
        if row['status']=='done':
            require(jobs[row['job']] is None and int(row['billed'])<=int(row['cap']),'Invalid billing')
            jobs[row['job']] = row
            total += int(row['billed'])
        require(float(row['cumulative_usd'])==16*total/2**40,'Ledger discrepancy')
    require(all(jobs.values()),'Outstanding jobs')
    sizes = json.loads((root/'results/temp_sizes.json').read_text())
    require(set(sizes)=={r['purpose'] for r in jobs.values() if r['purpose'].endswith('_temp')},'Missing sizes')
    require(all(int(t['expirationTime'])-int(t['creationTime'])==86400000 for t in sizes.values()),'Check expiry')
    gb = sum(int(t['numBytes']) for t in sizes.values())/2**30
    inputs = read_extract(root)
    report = json.loads((root/'proposals/report.json').read_text())
    replay = process(list(reversed(inputs)),version=report['rule_version'])
    for name,obj in replay.items():
        saved = json.loads((root/'proposals'/(name+'.json')).read_text())
        require(saved==json.loads(json.dumps(obj)),f'Non-reproducible {name}')
    cost = total*16/2**40
    require(cost<=15 and prior+cost+4<=CUMULATIVE_LIMIT_USD,'Budget violation')
    return dict(jobs=len(jobs),billed=total,analysis=cost,temp_gib=gb,storage=gb/300,
                prior=prior,cumulative=prior+cost+gb/300,remaining=CUMULATIVE_LIMIT_USD-prior-cost-gb/300)


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('root',type=Path)
    parser.add_argument('--prior',type=float,required=True)
    args = parser.parse_args()
    print(json.dumps(audit(args.root,args.prior),indent=2))
