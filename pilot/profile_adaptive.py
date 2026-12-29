"""Run ten audited profile consolidation iterations on a shared evidence index."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import os
import subprocess

from .extract import HEADER, PROJECT, REGION, RATE, TIB, GIB, bq, check, run
from .institution_extract import WORK
from .likely_match_convergence import ROOT as CONVERGENCE
from .profile_equilibrium import ledger, ref_of
from .profile_outward_scale import ROOT as OUTWARD, SQL as OUTWARD_SQL
from .publish_2026 import digest, read, show
from .publish_replay import write_sql
from .publish_seed_promotions import metadata
from .scope_reconciliation import save

ROOT=Path('reports/profile-adaptive-2014-2026-01')
SQL=Path(__file__).with_name('profile_adaptive_sql')
LIMIT=200
RESERVE=20

def inputs():
    outward=read(OUTWARD/'summary.json')
    old=read(OUTWARD/'inputs-before.json')
    picks={
        'final':ref_of(OUTWARD,'42final_temp'),'outward':ref_of(OUTWARD,'21checked_temp'),
        'likely':ref_of(CONVERGENCE,'19z_mapped_temp'),'retired':ref_of(OUTWARD,'45retired_temp'),
        'manual':ref_of(OUTWARD,'20z_manual_temp'),
        'works':next(k for k in old if k.endswith('_lm_works')),
        'features':ref_of(OUTWARD,'12features_temp'),
    }
    def inspect(ref):
        info=show(ref.replace('.',':',1))
        check(info['location']==REGION and info['type']=='TABLE','Unexpected source metadata')
        return ref,{key:info[key] for key in ('schema','etag','numRows','expirationTime')}
    with ThreadPoolExecutor(max_workers=8) as pool:
        pins=dict(pool.map(inspect,picks.values()))
    check(int(pins[picks['final']]['numRows'])==outward['census']['bylines']==245510500,
          'The audited source has changed size')
    save(ROOT/'inputs-before.json',pins)
    return picks,pins,outward

def execute(name,sql,pins):
    path=write_sql(ROOT/'sql',name,sql)
    dest=ROOT/'results'/f'{name}.json'
    if not dest.exists():
        run(ROOT,0,path,extra_reads=pins,analysis_limit=LIMIT-RESERVE,cumulative_limit=LIMIT,
            storage_reserve=RESERVE,allow_temp_function=True)
    else:
        check(any(x['purpose']==name and x['status']=='done' and x['sha256']==digest(path) for x in ledger(ROOT)),
              'Existing output has no matching receipt')
    return read(dest)

def main(prep=False):
    os.umask(0o077)
    check(subprocess.check_output(['gcloud','config','get-value','project'],text=True).strip()==PROJECT
          and bq('show',f'{PROJECT}:openalex_sept26').returncode==0,'Check the Scitility Cloud CLI session')
    (ROOT/'sql').mkdir(parents=True,exist_ok=True)
    (ROOT/'results').mkdir(exist_ok=True)
    if not (ROOT/'cost-ledger.csv').exists():
        (ROOT/'cost-ledger.csv').write_text(HEADER+'\n')
    refs,pins,outward=inputs()
    save(ROOT/'budget-plan.json',dict(cumulative_limit_usd=LIMIT,prior_usd=0,analysis_cap_usd=LIMIT-RESERVE,
        storage_reserve_usd=RESERVE,ai_calls=0,publication=False,baseline_sha256=digest(OUTWARD/'summary.json')))
    execute('10start','SELECT 1 AS session_ready',pins)
    udf=(OUTWARD/'sql/16name_udf.sql').read_text()
    execute('10w_names_udf',udf,pins)
    for path in sorted(SQL.glob('1*.sql')):
        query=path.read_text()
        for key,val in refs.items():
            query=query.replace(f'__{key.upper()}__',val)
        execute(path.stem,query,pins)
    if not prep:
        rounds(pins,outward)

def expanded_edges(sql,number=2):
    branches=['SELECT * FROM ar_evidence','SELECT * FROM ar_cross_evidence']
    if number>=4:
        branches.append('SELECT * FROM ar_variant_evidence')
    if number>=8:
        branches.append('SELECT * FROM ar_venue_evidence')
    return sql.replace('FROM ar_evidence e',f'FROM ({" UNION ALL ".join(branches)}) e')


def projected_retirements(opportunities,history):
    forecast={}
    for candidate in opportunities:
        strategy=candidate['strategy']
        seen=sum(int(row['eligible_profiles']) for recent in history[-2:] for row in recent['opportunities']
                 if row['strategy']==strategy)
        retired=sum(int(row['routes']) for recent in history[-2:] for row in recent['lanes']
                    if row['strategy']==strategy)
        forecast[strategy]=round(int(candidate['eligible_profiles'])*(retired+250)/(seen+2500))
    return forecast


def rounds(pins,outward):
    from .profile_adaptive_reports import render, update
    frame=read(ROOT/'results/19initial.json')[0]
    previous={k:int(v) for k,v in frame.items()}
    check(previous['profiles']==outward['census']['active_profiles'] and
          previous['provisional']==outward['census']['provisional_profiles'] and
          previous['bylines']==245510500,'Initial census does not match the reviewed draft')
    entries=[]
    for number in range(1,11):
        stop=ROOT/'STOP_AFTER_ROUND'
        if stop.exists() and number>int(stop.read_text().strip()):
            print(f'Stopped after audited iteration {number-1}',flush=True)
            return
        current=f'{number:02d}'
        last=f'{number-1:02d}'
        expansion={2:'30*.sql',4:'32*.sql',8:'34*.sql'}.get(number)
        if expansion:
            for path in sorted(SQL.glob(expansion)):
                query=path.read_text()
                if '__RAW__' in query:
                    raw_pin=read(OUTWARD/'inputs-after.json')[WORK]
                    save(ROOT/'venue-source-pin.json',metadata({WORK:raw_pin}))
                    works=next(ref for ref in pins if ref.endswith('_lm_works'))
                    query=query.replace('__RAW__',WORK).replace('__WORKS__',works)
                execute(path.stem,query,pins)

        def stage(step,kind,temp=False,primary=''):
            name=f'{19+number:02d}_{step}_{kind}'+('_temp' if temp else '')
            rule_file='reroute' if kind=='routes' and number>=6 else kind
            sql=(SQL/f'round-{rule_file}.sql').read_text()
            if kind=='edges' and number>=2:
                sql=expanded_edges(sql,number)
            sql=sql.replace('__R__',current).replace('__P__',last).replace('__PRIMARY__',primary)
            return execute(name,sql,pins)
        stage('a','edges',True)
        opportunities=stage('b','opportunity')
        primary=opportunities[0]['strategy'] if opportunities else 'likely-match'
        forecast=projected_retirements(opportunities,entries) if number>=4 else {}
        if forecast:
            primary=max(forecast,key=forecast.get)
        check(primary in ('likely-match','established-first retrieval','outward matching'),'Unexpected strategy')
        stage('c','routes',True,primary)
        stage('d','blocks',True)
        stage('e','accept',True)
        stage('f','map',True)
        stage('g','profiles',True)
        result={k:int(v) for k,v in stage('h','audit')[0].items()}
        check(result['profiles']==previous['profiles']-result['retired']
              and result['provisional']==previous['provisional']-result['retired_provisional']
              and result['bylines']==previous['bylines']
              and result['provisional_bylines']==previous['provisional_bylines']-result['established_bylines']
              and result['mapped']==result['unique_sources']==outward['census']['active_profiles']-result['profiles']
              and not (result['invalid'] or result['missing_explanation']),
              'The round failed its census or redirect audit')
        cases=stage('i','review')
        lanes=stage('j','lanes')
        counts=stage('k','declines')
        stage('l','deferred',True)
        analysis_at_close=next(float(x['cumulative_usd']) for x in ledger(ROOT)
                               if x['purpose']==f'{19+number:02d}_l_deferred_temp' and x['status']=='done')
        receipt=dict(round=number,primary_strategy=primary,opportunities=opportunities,lanes=lanes,declines=counts,
                     **result,analysis_usd=analysis_at_close)
        if forecast:
            receipt['projected_retirements']=forecast
        save(ROOT/f'round-{current}.json',receipt)
        render(ROOT,current,receipt,cases)
        entries.append(receipt)
        update(ROOT,entries,outward['census']['active_profiles'])
        print(f"Iteration {number}: {result['profiles']:,} active profiles, "
              f"{result['provisional_bylines']:,} provisional bylines, {result['retired']:,} retired",flush=True)
        previous=result
    metadata(pins)
    export_sql='''CREATE TEMP TABLE ar_export AS
SELECT a,b,strategy,best.reason AS rule,score,explanation,
 best.aw AS source_work,best.ak AS source_offset,UNIX_MICROS(best.ats) AS source_updated_at_us,
 best.bw AS witness_work,best.bk AS witness_offset,UNIX_MICROS(best.bts) AS witness_updated_at_us,__ROUND__ AS iteration
FROM ar_y__ROUND__'''
    body=' UNION ALL '.join(export_sql.split(' AS\n',1)[1].replace('__ROUND__',f'{i:02d}') for i in range(1,11))
    execute('90export_temp','CREATE TEMP TABLE ar_export AS\n'+body,pins)
    execute('91map_export_temp','CREATE TEMP TABLE ar_map_export AS\nSELECT * FROM ar_m10',pins)
    from .likely_match_scale_archive import archive
    total=outward['census']['active_profiles']-entries[-1]['profiles']
    archive('90export_temp','profile-route-delta',total,root=ROOT)
    archive('91map_export_temp','flattened-redirect-delta',total,root=ROOT)
    save(ROOT/'replay-contract.json',dict(input='profile-outward-scale-2014-2026-01',
         input_sha256=digest(OUTWARD/'summary.json'),scope_bylines=245510500,
         rule='Apply routes in iteration order to the audited outward profile reference. The last applicable route supplies the final explanation. Compose older redirect targets through the flattened delta and preserve existing sources.',
         published=False))
    store_cost(pins)


def store_cost(pins):
    def size(path):
        return int(show(ref_of(ROOT,path.stem).replace('.',':',1))['numBytes'])
    with ThreadPoolExecutor(max_workers=10) as pool:
        storage_bytes=sum(pool.map(size,(ROOT/'results').glob('*_temp.json')))
    billed=sum(int(x['billed'] or 0) for x in ledger(ROOT))
    analysis=billed*RATE/TIB
    storage=storage_bytes/GIB*.10/30
    check(analysis+storage<=LIMIT,'Budget exceeded')
    save(ROOT/'cost-summary.json',dict(billed_bytes=billed,bigquery_analysis_estimated_usd=analysis,
         one_day_temporary_storage_usd=storage,estimated_usd=analysis+storage,
         remaining_usd=LIMIT-analysis-storage,limit_usd=LIMIT,ai_calls=0))

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--prep',action='store_true')
    main(parser.parse_args().prep)
