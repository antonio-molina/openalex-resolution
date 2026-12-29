"""Corpus-scale recurring-teams draft, with the reviewed release as immutable input."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import argparse
import json
import os

from .extract import GIB, HEADER, RATE, REGION, TIB, check, run
from .profile_broader_scale import ROOT as ASSIGNMENTS
from .profile_equilibrium import ledger, ref_of
from .profile_two_arm import ROOT as PILOT, wire
from .publish_2026 import digest, read, show
from .publish_replay import write_sql
from .publish_seed_promotions import FIELDS, metadata
from .scope_reconciliation import save

ROOT = Path('reports/profile-team-scale-2014-2026-01')
SQL = Path(__file__).with_name('profile_team_scale_sql')
PROJECT_CAP = 200
STORAGE_RESERVE = 4
SHARDS = 8


def runner():
    os.umask(0o077)
    for folder in ('sql','results'):
        (ROOT / folder).mkdir(parents=True, exist_ok=True)
    if not (ROOT / 'cost-ledger.csv').exists():
        (ROOT / 'cost-ledger.csv').write_text(HEADER+'\n')
    refs,pins=wire()
    for key,stage in (('separations','72_separations_temp'),('control','72_portfolio_edges_temp')):
        ref=ref_of(ASSIGNMENTS,stage)
        obj=show(ref.replace('.',':',1))
        check(obj['location']==REGION,'Unexpected region')
        refs[key]=ref
        pins[ref]={k:obj[k] for k in FIELDS if k in obj}
    save(ROOT/'inputs-before.json',pins)
    prior=read(PILOT/'pilot-summary.json')['cumulative_usd']
    save(ROOT/'budget-plan.json',dict(prior_usd=prior,cap_usd=PROJECT_CAP,storage_reserve_usd=STORAGE_RESERVE,
                                     analysis_cap_usd=PROJECT_CAP-prior-STORAGE_RESERVE,shards=SHARDS,ai_calls=0))

    def execute(name,text):
        for key,ref in refs.items():
            text=text.replace(f'__{key.upper()}__',ref)
        path=write_sql(ROOT/'sql',name,text)
        if (ROOT/'results'/f'{name}.json').exists():
            check(any(x['purpose']==name and x['status']=='done' and x['sha256']==digest(path)
                      for x in ledger(ROOT)), 'Saved stage differs from the ledger')
            return
        run(ROOT,prior,path,extra_reads=pins,analysis_limit=PROJECT_CAP-prior-STORAGE_RESERVE,
            cumulative_limit=PROJECT_CAP,storage_reserve=STORAGE_RESERVE,allow_temp_function=True)

    def complete():
        save(ROOT/'inputs-after.json',metadata(pins))
        def size(path):
            ref=ref_of(ROOT,path.stem)
            return int(show(ref.replace('.',':',1))['numBytes'])
        with ThreadPoolExecutor(max_workers=8) as pool:
            storage=sum(pool.map(size,(ROOT/'results').glob('*_temp.json')))/GIB*.10/30
        billed=sum(int(x['billed'] or 0) for x in ledger(ROOT))
        analysis=billed*RATE/TIB
        check(storage<=STORAGE_RESERVE and prior+analysis+storage<=PROJECT_CAP,'Budget exceeded')
        save(ROOT/'cost-summary.json',dict(analysis_usd=analysis,billed_bytes=billed,
             one_day_temporary_storage_usd=storage,incremental_estimated_usd=analysis+storage,
             cumulative_estimated_usd=prior+analysis+storage,remaining_usd=PROJECT_CAP-prior-analysis-storage,ai_calls=0))
    return execute,complete


def literal(rows):
    return json.dumps(json.dumps(rows,ensure_ascii=True,separators=(',',':'))).replace(';',r'\u003b')


def cache_stages():
    cached=read(ROOT/'cached-orcid-review-input.json')
    profiles=sorted({r[k] for r in cached['cases'] for k in ('a','b')})
    for stem,key,rows in (('59f_cached_raw_confirmations','__CACHED_POSITIONS__',cached['positions']),
                          ('59g_cached_profile_counts','__CACHED_REFS__',profiles)):
        yield stem,(SQL/(stem+'.template')).read_text().replace(key,literal(rows))


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--end',type=int,default=14)
    parser.add_argument('--review-evidence',action='store_true')
    parser.add_argument('--public-keys',action='store_true')
    parser.add_argument('--cached-keys',action='store_true')
    args=parser.parse_args()
    execute,complete=runner()
    if args.cached_keys:
        for name,text in cache_stages():
            execute(name,text)
        return
    if args.public_keys:
        path=SQL/'59e_exact_public_keys.sql'
        execute(path.stem,path.read_text())
        return
    if args.review_evidence:
        for path in sorted(SQL.glob('*.sql')):
            if 68<=int(path.stem[:2])<=74:
                execute(path.stem,path.read_text())
        return
    execute('10start','SELECT 1 AS session_ready')
    stages={path.stem:path.read_text() for path in SQL.glob('*.sql') if int(path.stem[:2])<=args.end}
    if args.end>=20:
        template=(SQL/'20_edges.template').read_text()
        stages.update({f'20_edges_s{shard}_temp':template.replace('__SHARD__',str(shard))
                       for shard in range(SHARDS)})
    if args.end>=34:
        stages['16name_udf']=(Path('reports/profile-outward-scale-2014-2026-01/sql/16name_udf.sql')).read_text()
    if args.end>=30:
        union=' UNION ALL '.join(f'SELECT * FROM ct_edges_{shard}' for shard in range(SHARDS))
        stages['30_candidates_temp']=stages['30_candidates_temp'].replace('__EDGE_UNION__',union)
    if args.end>=59:
        old=read(PILOT/'shadow-decisions.json')
        selected=sorted({r['source'] for r in old if r['blocker']=='competing_candidates'})
        stages['59a_tied_public_panel_temp']=stages['59a_tied_public_panel_temp'].replace('__PILOT_REFS__',literal(selected))
        if args.end>=77:
            stages['77_review_pilot_cases']=stages['77_review_pilot_cases'].replace('__PILOT_REFS__',literal(selected))
    if args.end>=60:
        stages.update(cache_stages())
        public=read(ROOT/'orcid-reviewed-overlay.json')
        verdicts=[r for r in public['results'] if r['outcome'] in
                  ('verified_misalignment_removed','supported_same_identity_with_two_accounts',
                   'context_supported_multiple_accounts')]
        for stem,key,rows in (('60_public_merges','__VERDICTS__',verdicts),
                              ('61_corrections','__CORRECTIONS__',public['corrections'])):
            stages[stem+'_temp']=(SQL/(stem+'.template')).read_text().replace(key,literal(rows))
    for name,text in sorted(stages.items()):
        execute(name,text)
    if args.end>=60:
        complete()


if __name__=='__main__':
    main()
