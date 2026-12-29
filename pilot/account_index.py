"""Read-only newest-first pilot of ORCID-indexed provisional profile clustering."""
import csv
import json
import os
from pathlib import Path
import subprocess

from .extract import HEADER, PROJECT, check, run
from .full_export import temporary_table
from .newest_profile_pilot import ROOT as PREVIOUS, inputs
from .post_correction import fingerprint
from .publish_2026 import digest, read
from .publish_replay import write_sql
from .representative_history_extract import storage_receipt
from .scope_reconciliation import save

ROOT = Path('reports/account-index-pilot-01')
SQL = Path(__file__).with_name('account_index_sql')


def main():
    check(subprocess.check_output(['gcloud','config','get-value','project'],text=True).strip()==PROJECT
          and subprocess.check_output(['gcloud','auth','list','--filter=status:ACTIVE',
                                       '--format=value(account)'],text=True).strip(),
          'Unexpected Cloud configuration')
    release, refs, pins = inputs()
    storage = read(PREVIOUS/'temporary-storage.json')['tables']
    for key, stage in (('eligible','11eligible_temp'),('recent','12sample_temp'),('anchored','20anchor_sample_temp')):
        ref = temporary_table(read(PREVIOUS/'results'/f'{stage}.json')['job']).replace(':','.',1)
        refs[key] = ref
        pins[ref] = {k:storage[stage][k] for k in ('numRows','numBytes','expirationTime')}
    before = fingerprint(pins)
    (ROOT/'results').mkdir(mode=0o700,parents=True,exist_ok=True)
    (ROOT/'sql').mkdir(exist_ok=True)
    ledger = ROOT/'cost-ledger.csv'
    if not ledger.exists():
        ledger.write_text(HEADER+'\n')
    prior = read(PREVIOUS/'summary.json')['costs']['estimated_total_usd']
    save(ROOT/'budget.json',dict(limit_usd=150,prior_usd=prior,pilot_scan_ceiling_usd=12,
                                source_release=release['release_id']))
    save(ROOT/'inputs-before.json',before)
    manual=read(Path('reports/established-subsets-01/review-constraints.json'))
    refs['manual_refs']=json.dumps(sorted({row['kept_separate'] for row in manual}))
    stages={'10start':'SELECT 1 AS session_ready\n'}
    stages.update({p.stem:p.read_text() for p in SQL.glob('*.sql')})
    for name, sql in sorted(stages.items()):
        for key, ref in refs.items():
            sql=sql.replace(f'__{key.upper()}__',ref)
        path=write_sql(ROOT/'sql',name,sql)
        if (ROOT/'results'/f'{name}.json').exists():
            with ledger.open() as stream:
                check(any(r['purpose']==name and r['status']=='done' and r['sha256']==digest(path)
                          for r in csv.DictReader(stream)),'Saved query differs from receipt')
        else:
            run(ROOT,prior,path,extra_reads=pins,analysis_limit=12,cumulative_limit=150,minimum_cap=192*2**20)
    check(fingerprint(pins)==before,'A published input changed')
    save(ROOT/'inputs-after.json',before)
    storage_receipt(ROOT)


if __name__=='__main__':
    os.umask(0o077)
    main()
