"""Run a bounded broader retrieval and exact ORCID byline pilot."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import os

from .extract import HEADER, PROJECT, REGION, RATE, TIB, GIB, bq, check, run
from .profile_adaptive import ROOT as ADAPTIVE
from .profile_equilibrium import ledger, ref_of
from .profile_outward_scale import ROOT as OUTWARD
from .publish_2026 import digest, read, show
from .publish_replay import write_sql
from .scope_reconciliation import save

ROOT=Path('reports/profile-broader-byline-pilot-01')
SQL=Path(__file__).with_name('profile_broader_sql')
LIMIT=200
ANALYSIS=16
RESERVE=4


def wire():
    check(bq('show',f'{PROJECT}:openalex_sept26').returncode==0,'Check the Scitility BigQuery account')
    state=read(ADAPTIVE/'replay-contract.json')
    check(state['round']==6 and not state['published'] and state['scope_bylines']==245510500,
          'The baseline is not the audited round 6 checkpoint')
    refs={k:ref_of(ADAPTIVE,v) for k,v in {
        'base':'11base_temp','map':'25_f_map_temp','profiles':'25_g_profiles_temp',
        'old_edges':'25_a_edges_temp','manual':'18manual_temp'}.items()}
    refs['features']=ref_of(OUTWARD,'12features_temp')
    refs['works']=next(k for k in read(OUTWARD/'inputs-before.json') if k.endswith('_lm_works'))
    def pin(ref):
        obj=show(ref.replace('.',':',1))
        check(obj['location']==REGION and obj['type']=='TABLE','Unexpected source metadata')
        return ref,{key:obj[key] for key in ('schema','etag','numRows','expirationTime')}
    with ThreadPoolExecutor(max_workers=8) as pool:
        pins=dict(pool.map(pin,refs.values()))
    check(int(pins[refs['base']]['numRows'])==245510500
          and int(pins[refs['profiles']]['numRows'])==74425240,'Scope changed')
    save(ROOT/'inputs-before.json',pins)
    return refs,pins


def execute(name,query,pins,prior):
    path=write_sql(ROOT/'sql',name,query)
    result=ROOT/'results'/f'{name}.json'
    if result.exists():
        check(any(x['purpose']==name and x['status']=='done' and x['sha256']==digest(path)
                  for x in ledger(ROOT)),'A pilot receipt does not match its SQL')
    else:
        run(ROOT,prior,path,extra_reads=pins,analysis_limit=ANALYSIS,cumulative_limit=LIMIT,
            storage_reserve=RESERVE,allow_temp_function=True)
    return read(result)


def main(end=99):
    os.umask(0o077)
    (ROOT/'sql').mkdir(parents=True,exist_ok=True)
    (ROOT/'results').mkdir(exist_ok=True)
    if not (ROOT/'cost-ledger.csv').exists():
        (ROOT/'cost-ledger.csv').write_text(HEADER+'\n')
    refs,pins=wire()
    prior=read(ADAPTIVE/'cost-summary.json')['estimated_usd']
    save(ROOT/'budget-plan.json',dict(prior_usd=prior,cumulative_limit_usd=LIMIT,
         analysis_cap_usd=ANALYSIS,storage_reserve_usd=RESERVE,ai_calls=0,
         checkpoint_sha256=digest(ADAPTIVE/'replay-contract.json')))
    execute('10start','SELECT 1 AS session_ready',pins,prior)
    strict=(OUTWARD/'sql/16name_udf.sql').read_text()
    execute('10w_names_udf',strict,pins,prior)
    for path in sorted(SQL.glob('*.sql')):
        if int(path.stem[:2])>end:
            continue
        sql=path.read_text()
        for key,val in refs.items():
            sql=sql.replace(f'__{key.upper()}__',val)
        execute(path.stem,sql,pins,prior)


def costs():
    prior=read(ROOT/'budget-plan.json')['prior_usd']
    billed=sum(int(x['billed'] or 0) for x in ledger(ROOT))
    def size(path):
        return int(show(ref_of(ROOT,path.stem).replace('.',':',1))['numBytes'])
    with ThreadPoolExecutor(max_workers=8) as pool:
        storage_bytes=sum(pool.map(size,(ROOT/'results').glob('*_temp.json')))
    analysis=billed*RATE/TIB
    storage=storage_bytes/GIB*.10/30
    check(analysis+storage<=ANALYSIS+RESERVE and prior+analysis+storage<=LIMIT,'Pilot cap exceeded')
    result=dict(billed_bytes=billed,bigquery_analysis_estimated_usd=analysis,
         one_day_temporary_storage_usd=storage,estimated_pilot_usd=analysis+storage,
         cumulative_usd=prior+analysis+storage,remaining_usd=LIMIT-prior-analysis-storage,ai_calls=0)
    save(ROOT/'cost-summary.json',result)
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--end',type=int,default=99)
    main(parser.parse_args().end)
