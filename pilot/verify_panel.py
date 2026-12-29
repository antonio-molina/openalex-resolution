"""Requery just the staged name universe in the same session, never the source."""
import argparse
import json
import re
from pathlib import Path
from .budget import CUMULATIVE_LIMIT_USD
from .extract import run, check
from .panel import verify_sql


def verify(root,prior):
    blocks = json.loads((root/'results/18blocks.json').read_text())
    path = root/'29panel.sql'
    sql = verify_sql(blocks)
    if path.exists():
        check(path.read_text()==sql,'Panel changed')
    else:
        path.write_text(sql)
    run(root,prior,path)
    row = json.loads((root/'results/29panel.json').read_text())[0]
    check(int(row['differences'])==0 and int(row['blocks'])==len(blocks),'Panel replay mismatch')


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('run_id')
    parser.add_argument('--prior',type=float,required=True)
    opt = parser.parse_args()
    check(re.fullmatch(r'pilot-[a-z0-9-]+',opt.run_id) and 0<=opt.prior<CUMULATIVE_LIMIT_USD-4,'Invalid inputs')
    verify(Path('reports')/opt.run_id,opt.prior)
