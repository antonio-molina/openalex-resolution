"""Read size and expiration metadata only for this run's session tables."""
import argparse
import csv
import json
from pathlib import Path
import re

from .extract import bq, check, PROJECT


def collect(root):
    output = root/'results/temp_sizes.json'
    sizes = json.loads(output.read_text()) if output.exists() else {}
    with (root/'cost-ledger.csv').open() as f:
        rows = list(csv.DictReader(f))
    for row in rows:
        stage = row['purpose']
        if stage in sizes or row['status']!='done' or not stage.endswith('_temp'):
            continue
        job = json.loads(bq('show','-j',row['job']).stdout)
        t = job['statistics']['query']['ddlTargetTable']
        check(t['projectId']==PROJECT and t['datasetId'].startswith('_'),'Unexpected destination')
        table = json.loads(bq('show',f"{PROJECT}:{t['datasetId']}.{t['tableId']}").stdout)
        sizes[stage] = {k:table[k] for k in ('numRows','numBytes','creationTime','expirationTime')}
        output.write_text(json.dumps(sizes,indent=2))


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('run_id')
    args = parser.parse_args()
    check(re.fullmatch(r'pilot-[a-z0-9-]+',args.run_id),'Invalid run name')
    collect(Path('reports')/args.run_id)
