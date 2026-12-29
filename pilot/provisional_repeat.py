"""Reassess the published provisional corpus without modifying its release."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
import os
from pathlib import Path
import subprocess

from .extract import HEADER, PROJECT, REGION, check, run
from .institution_extract import IMPORTER, WORK
from .provisional_scale import ROOT as PRIOR_REVIEW, SQL as STANDARD, BUDGET
from .publish_2026 import digest, read, show
from .publish_provisional import ROOT as BASELINE, HOLDS
from .publish_replay import write_sql
from .scope_reconciliation import save

ROOT=Path('reports/provisional-corpus-02')
SQL=Path(__file__).with_name('provisional_repeat_sql')


def inputs():
    release=read(BASELINE/'release.json')['manifest']
    check(release['state']=='validated' and digest(IMPORTER)==release['importer_sha256'],'Expected validated published scope')
    base=f"{PROJECT}.{release['release_id']}"
    previous=read(PRIOR_REVIEW/'inputs-after.json')
    metadata=read(BASELINE/'output-schema.json')
    reusable={r['stage']:r for r in read(PRIOR_REVIEW/'temporary-tables.json')}
    chosen=dict(old_inventory='13inventory_temp',scope='11work_scope_temp',topics='21topics_temp',
                affiliations='22affiliations_temp',old_groups='35provisional_delta_temp')
    params={'base':base,'raw':WORK,**{key:reusable[stage]['table'].replace(':','.',1) for key,stage in chosen.items()}}
    expected={f'{base}.{name}':metadata[name] for name in ('group_profiles','authorship_assignments','profile_redirects',
                                                           'release_manifest','provisional_index','provisional_profiles',
                                                           'prior_standalone_hold_history','journal_priority_works',*HOLDS)}
    expected[WORK]=previous[WORK]
    for key,stage in chosen.items():
        item=reusable[stage]
        expected[params[key]]=dict(type='TABLE',numRows=str(item['rows']),numBytes=str(item['bytes']),
                                   expirationTime=str(item['expiration_ms']))

    def verify(pair):
        ref,values=pair
        info=show(ref.replace('.',':',1))
        check(info['location']==REGION and all(info.get(k)==v for k,v in values.items()),f'Pinned input changed: {ref}')
        return ref,{k:info[k] for k in ('etag','schema','location','tableReference') if k in info}

    with ThreadPoolExecutor(max_workers=5) as pool:
        observed=dict(pool.map(verify,expected.items()))
    return observed,params,release


def templates():
    reusable=set(range(15,21))|set(range(23,28))|{30,31,32,33,49,50,51,53,80}
    result={p.stem:p.read_text() for p in STANDARD.glob('*.sql') if int(p.stem[:2]) in reusable}
    result.update((p.stem,p.read_text()) for p in SQL.glob('*.sql'))
    result.update({'10start':'SELECT 1 AS session_ready\n',
                   '11work_scope_temp':'CREATE TEMP TABLE current_works AS\nSELECT * FROM `__SCOPE__`\n',
                   '21topics_temp':'CREATE TEMP TABLE current_topics AS\nSELECT * FROM `__TOPICS__`\n',
                   '22affiliations_temp':'CREATE TEMP TABLE informative_affiliations AS\nSELECT * FROM `__AFFILIATIONS__`\n',
                   '18compatible_names_temp':(SQL.parent/'seed_affiliation_sql/25compatible_names_temp.sql').read_text()})
    result['23context_positions_temp']=result['23context_positions_temp'].replace("i.profile_state='grouped'", 
                        "i.profile_state='grouped' AND i.prior_reason!='same_seed_name_affiliation_topic'")
    return result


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
    initial=ROOT/'inputs-before.initial.json'
    if initial.exists():
        check(all(before.get(k)==v for k,v in read(initial).items()),'An earlier pinned input changed')
    save(ROOT/'inputs-before.json',before)
    prior=read(BASELINE/'cost-summary.json')['cumulative_estimated_usd']
    for stage,sql in sorted(templates().items()):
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
            run(ROOT,prior,path,extra_reads=before,analysis_limit=30,cumulative_limit=BUDGET)
        if stage=='14inventory_audit':
            a={k:int(v) for k,v in read(result)[0].items()}
            check(a['positions']==release['authorships'] and a['provisional']==release['provisional_bylines']
                  and a['provisional_profiles']==release['provisional_profiles']
                  and a['assigned_holds']==release['existing_assigned_holds'],'Published inventory did not reconcile')
    if end>=80:
        check(inputs()[0]==before,'Published inputs changed while scoring')
        save(ROOT/'inputs-after.json',before)


if __name__=='__main__':
    os.umask(0o077)
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--end',type=int,default=80)
    execute(parser.parse_args().end)
