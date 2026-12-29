"""Extract a bounded read-only sample from the validated round 29 release."""
import csv
import json
import os
from pathlib import Path
import subprocess

from .extract import GIB, HEADER, PROJECT, REGION, RATE, TIB, check, run
from .institution_extract import IMPORTER, WORK
from .profile_equilibrium import ROOT as REVIEW, ledger, ref_of, round_path
from .publish_2026 import digest, read, show
from .publish_equilibrium import ROOT as PUBLISHED
from .publish_replay import write_sql
from .publish_seed_promotions import metadata
from .scope_reconciliation import save

ROOT=Path('reports/likely-match-pilot-01')
SQL=Path(__file__).with_name('likely_match_sql')


def truth_panel():
    panel=read(REVIEW/'quality-audit/input-labels.json')
    selected={}
    for row in sorted(panel,key=lambda c:(c['verdict']!='verified_mismatch',c['left'])):
        left=tuple(row['left'])
        if left not in selected and len(selected)<24:
            selected[left]=dict(row,id=f'control-{len(selected)+1:02d}')
    return list(selected.values())


def extract():
    os.umask(0o077)
    check(subprocess.check_output(['gcloud','config','get-value','project'],text=True).strip()==PROJECT,
          'Unexpected cloud project')
    publication=read(PUBLISHED/'release.json')
    manifest=publication['manifest']
    check(manifest['state']=='validated' and manifest['reviewed_round']==29
          and manifest['importer_sha256']==digest(IMPORTER),'Unexpected source release')
    release=f"{PROJECT}.{manifest['release_id']}"
    expected=ref_of(round_path(29),'26applied_temp')
    working=show(expected.replace('.',':',1))
    check(working['location']==REGION and int(working['numRows'])==manifest['authorships'],
          'Attested working snapshot expired or changed')
    pins={expected:{k:working[k] for k in ('etag','numRows','schema','expirationTime')}}
    published_schema=read(PUBLISHED/'output-schema.json')
    for table in ('authorship_assignments','release_manifest','orcid_corrections'):
        pins[f'{release}.{table}']=published_schema[table]
    pins[WORK]=read(PUBLISHED/'inputs-after.json')[WORK]
    before=metadata(pins)
    (ROOT/'results').mkdir(mode=0o700,parents=True,exist_ok=True)
    (ROOT/'sql').mkdir(exist_ok=True)
    before_path=ROOT/'inputs-before.json'
    if before_path.exists():
        check(read(before_path)==before,'Pilot input pin changed')
    else:
        save(before_path,before)
    if not (ROOT/'cost-ledger.csv').exists():
        (ROOT/'cost-ledger.csv').write_text(HEADER+'\n')
    prior=publication['cost']['cumulative_estimated_usd']
    save(ROOT/'budget-plan.json',dict(prior_estimated_usd=prior,pilot_analysis_cap_usd=10,
        temporary_storage_reserve_usd=.50,cumulative_cap_usd=100,vertex_ai_calls=0))
    controls=truth_panel()
    save(ROOT/'independent-control-inputs.json',controls)
    control_sql='['+','.join(f"STRUCT('{c['id']}' AS id,{w} AS w,{k} AS k,TIMESTAMP({json.dumps(t)}) AS ts)"
        for c in controls for w,k,t in [c['left']])+']'
    stages={'10start':'SELECT 1 AS session_ready\n'} | {p.stem:p.read_text() for p in SQL.glob('*.sql')}
    for name,sql in sorted(stages.items()):
        for marker,value in dict(positions=expected,raw=WORK,release=release,controls=control_sql).items():
            sql=sql.replace(f'__{marker.upper()}__',value)
        path=write_sql(ROOT/'sql',name,sql)
        receipt=ROOT/'results'/f'{name}.json'
        if receipt.exists():
            check(any(x['purpose']==name and x['status']=='done' and x['sha256']==digest(path) for x in ledger(ROOT)),
                  'Query receipt differs from pinned SQL')
        else:
            run(ROOT,prior,path,extra_reads=[*pins,f'{release}.authorship_assignments'],analysis_limit=10,
                cumulative_limit=100,storage_reserve=.50)
    after=metadata(pins)
    check(before==after,'A source or published input changed')
    save(ROOT/'inputs-after.json',after)
    billed=sum(int(x['billed'] or 0) for x in ledger(ROOT))
    temporary=sum(int(show(ref_of(ROOT,p.stem).replace('.',':',1))['numBytes'])
               for p in (ROOT/'results').glob('*_temp.json'))
    analysis=billed*RATE/TIB
    storage=temporary/GIB*.10/30
    check(storage<=.50 and prior+analysis+storage<100,'Pilot budget exceeded')
    save(ROOT/'cost-summary.json',dict(billed_bytes=billed,sql_estimated_usd=analysis,
        one_day_storage_estimated_usd=storage,incremental_estimated_usd=analysis+storage,
        cumulative_estimated_usd=prior+analysis+storage,remaining_usd=100-prior-analysis-storage,vertex_ai_calls=0))


if __name__=='__main__':
    extract()
