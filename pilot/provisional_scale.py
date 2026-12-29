"""Private corpus-wide provisional resolution from the pinned Round 3 and journal-priority inventory."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
import os
from pathlib import Path
import subprocess

from .extract import HEADER, PROJECT, REGION, check, run
from .full_export import temporary_table
from .institution_extract import IMPORTER, WORK
from .provisional_cloud import RELEASE, ROOT as BOOTSTRAP
from .publish_2026 import digest, read, show
from .publish_replay import write_sql
from .scope_reconciliation import save

ROOT=Path('reports/provisional-corpus-01')
SQL=Path(__file__).with_name('provisional_scale_sql')
BUDGET=150
SOURCE=Path('reports/seed-affiliation-repeat-02')


def inputs():
    release=read(RELEASE/'release.json')['manifest']
    check(release['state']=='validated' and digest(IMPORTER)==release['importer_sha256'],'Importer or release changed')
    base=f"{PROJECT}.{release['release_id']}"
    frozen=read(SOURCE/'temporary-inputs.json')
    frozen_meta=read(SOURCE/'temporary-source-metadata.json')
    cloud=BOOTSTRAP/'cloud'
    old=read(cloud/'inputs-after.json')
    schemas=read(RELEASE/'output-schema.json')
    new_work=temporary_table(read(cloud/'results/14new_works_temp.json')['job']).replace(':','.',1)
    versions={f'{base}.{name}':schemas[name] for name in ('group_profiles','authorship_assignments','profile_redirects','release_manifest')}
    expected={WORK:old[WORK],**versions,new_work:{'numRows':'9401'},
              **{frozen[k]:frozen_meta[k] for k in ('work_scope','rule_positions')}}
    def inspect(entry):
        ref,attributes=entry
        data=show(ref.replace('.',':',1))
        check(data['location']==REGION and all(data.get(k)==v for k,v in attributes.items()),f'Pinned input changed: {ref}')
        return ref,{k:data[k] for k in ('etag','schema','location','tableReference') if k in data}

    with ThreadPoolExecutor(max_workers=5) as pool:
        observed=dict(pool.map(inspect,expected.items()))
    params=dict(work_scope=frozen['work_scope'],positions=frozen['rule_positions'],base=base,new_works=new_work,raw=WORK)
    return observed,params,release


def execute(end):
    (ROOT/'results').mkdir(mode=0o700,parents=True,exist_ok=True)
    (ROOT/'sql').mkdir(exist_ok=True)
    ledger=ROOT/'cost-ledger.csv'
    if not ledger.exists():
        ledger.write_text(HEADER+'\n')
    check(subprocess.check_output(['gcloud','config','get-value','project'],text=True).strip()==PROJECT
          and subprocess.check_output(['gcloud','auth','list','--filter=status:ACTIVE',
                                       '--format=value(account)'],text=True).strip(),'Unexpected Cloud configuration')
    before,parameters,release=inputs()
    save(ROOT/'inputs-before.json',before)
    names=SQL.parent/'seed_affiliation_sql/25compatible_names_temp.sql'
    stages=[('10start','SELECT 1 AS session_ready\n'),('18compatible_names_temp',names.read_text())]
    stages.extend((p.stem,p.read_text()) for p in SQL.glob('*.sql'))
    stages.sort()
    for stage,sql in stages:
        if int(stage[:2])>end:
            break
        for key,value in parameters.items():
            sql=sql.replace(f'__{key.upper()}__',value)
        path=write_sql(ROOT/'sql',stage,sql)
        result=ROOT/'results'/f'{stage}.json'
        if result.exists():
            with ledger.open() as stream:
                check(any(r['purpose']==stage and r['status']=='done' and r['sha256']==digest(path)
                          for r in csv.DictReader(stream)),'Saved stage lacks an exact job receipt')
        else:
            run(ROOT,0,path,extra_reads=before,analysis_limit=40,cumulative_limit=BUDGET)
        if stage=='14inventory_audit':
            a={k:int(v) for k,v in read(result)[0].items()}
            check(a['positions']==release['authorships']+22429 and a['provisional']==208158246
                  and a['lifted_holds']==release['standalone_held'],'The inventory does not reconcile with the reviewed bootstrap')
    if end>=80:
        check(inputs()[0]==before,'Published inputs changed while scoring')
        save(ROOT/'inputs-after.json',before)


if __name__=='__main__':
    os.umask(0o077)
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--end',type=int,default=80)
    execute(parser.parse_args().end)
