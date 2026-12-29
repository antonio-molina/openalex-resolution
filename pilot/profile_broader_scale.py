"""Corpus-wide contextual retrieval and exact ORCID placement from round 6."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import os

from .extract import HEADER, PROJECT, REGION, RATE, TIB, GIB, bq, check, run
from .institution_extract import WORK
from .profile_adaptive import ROOT as ADAPTIVE
from .profile_broader import ROOT as PILOT
from .profile_equilibrium import ledger, ref_of
from .profile_outward_scale import ROOT as OUTWARD, SQL as SHARED
from .provisional_seed_scale_udf import name_source
from .publish_2026 import digest, read, show
from .publish_replay import write_sql
from .publish_seed_promotions import metadata
from .scope_reconciliation import save

ROOT=Path('reports/profile-broader-scale-2014-2026-01')
SQL=Path(__file__).with_name('profile_broader_scale_sql')
KEY_SHARDS=32
EDGE_GROUPS=16
PROOF_GROUPS=8
CAP=148
RESERVE=12
REUSE=('12features_temp','13profiles_temp','14scope','18_roster_temp','19_edges_temp',
       '20routes_temp','20x_candidate_names_temp','22cohorts_temp','23pairs_temp',
       '24merge_positions_temp','25merge_overlap_temp','26merge_guards_temp','27_merge_proof_temp',
       '28merge_scores_temp','29directed_temp','30merge_candidates_temp','31merges_temp',
       '32established_temp','34preferred_temp','42final_temp','43final_profiles_temp','44census',
       '45retired_temp','47positions','47a_exact_scope','49outcomes','50decision_counts','51merge_counts',
       '52a_attachment_witnesses','52b_merge_witnesses','52c_complete_groups',
       '54review_cases_temp','55review_keys_temp','56review_works_temp','57review_names_temp',
       '58review_aff_temp','59review_details','60review_cases','61attachment_transport_temp',
       '62merge_transport_temp','63retired_transport_temp','64transport_audit')


def wire():
    check(bq('show',f'{PROJECT}:openalex_sept26').returncode==0,'Check the Scitility BigQuery account')
    scope=read(ADAPTIVE/'replay-contract.json')
    check(scope['round']==6 and not scope['published'],'Expected the audited round 6 checkpoint')
    seed=read(OUTWARD/'inputs-before.json')
    x={key:ref_of(ADAPTIVE,stage) for key,stage in {
        'base':'11base_temp','map':'25_f_map_temp','round6':'25_g_profiles_temp',
        'manual':'18manual_temp','adaptive_edges':'17evidence_temp'}.items()}
    x.update(works=next(ref for ref in seed if ref.endswith('_lm_works')),
             features=ref_of(OUTWARD,'12features_temp'),outward_retired=ref_of(OUTWARD,'45retired_temp'),
             convergence=next(ref for ref in seed if ref.endswith('_lm_routes')),
             published=next(ref for ref in seed if ref.endswith('.profile_redirects')),raw=WORK)
    def inspect(ref):
        obj=show(ref.replace('.',':',1))
        check(obj['location']==REGION,'Unexpected region')
        return ref,{key:obj[key] for key in ('etag','schema','numRows','expirationTime') if key in obj}
    with ThreadPoolExecutor(max_workers=8) as pool:
        pins=dict(pool.map(inspect,x.values()))
    check(int(pins[x['base']]['numRows'])==245510500 and
          int(pins[x['round6']]['numRows'])==74425240 and
          int(pins[x['map']]['numRows'])==1098873,'The pinned scope differs from round 6')
    if WORK in seed:
        check(all(seed[WORK].get(key)==value for key,value in pins[WORK].items()),'The raw source metadata changed')
    return x,pins


def stages(end):
    source={}
    for name in REUSE:
        for ext in ('.sql','.template'):
            file=SHARED/(name+ext)
            if file.exists():
                source[name]=file
    source.update({p.stem:p for ext in ('*.sql','*.template') for p in SQL.glob(ext)})
    out={'10start':'SELECT 1 AS session_ready'}
    if end>=16:
        out['16name_udf']=(OUTWARD/'sql/16name_udf.sql').read_text()
        body=name_source()+'\n'+(Path(__file__).with_name('likely_match_scale_sql')/'name-typo.js').read_text()
        out['16typo_udf']="CREATE TEMP FUNCTION broader_name_typo(payload STRING) RETURNS STRING LANGUAGE js AS r'''"+body+"'''"
    for name,path in source.items():
        if int(name[:2])>end:
            continue
        sql=path.read_text()
        if path.suffix=='.sql':
            if name=='20routes_temp':
                sql=sql.replace('evidence LIMIT 16','evidence LIMIT 32')
            if name=='49outcomes':
                sql=sql.replace("COUNTIF(a.explanation IS NULL", "COUNTIF(a.rule='same_effective_orcid') AS exact_orcid_attachments,\n COUNTIF(a.explanation IS NULL")
            out[name]=sql
            continue
        number,suffix=name.split('_',1)
        is_key='__KEY_SHARD_PAD__' in sql
        if '__EDGE_GROUP_PAD__' in sql:
            width=KEY_SHARDS//EDGE_GROUPS
            for part in range(EDGE_GROUPS):
                members=range(part*width,(part+1)*width)
                keys=' UNION ALL '.join(f'SELECT * FROM os_keys_{p:02d} WHERE shard IN ({",".join(map(str,members))})'
                                        for p in range(4))
                rosters=' UNION ALL '.join(f'SELECT * FROM os_roster_{p:02d}' for p in members)
                out[f'{number}p{part:02d}_{suffix}']=sql.replace('__EDGE_GROUP_PAD__',f'{part:02d}').replace(
                    '__EDGE_KEY_UNION__',keys).replace('__EDGE_ROSTER_UNION__',rosters)
            continue
        if '__PROOF_GROUP_PAD__' in sql:
            width=KEY_SHARDS//PROOF_GROUPS
            for part in range(PROOF_GROUPS):
                union=' UNION ALL '.join(f'SELECT * FROM os_roster_{p:02d}'
                                         for p in range(part*width,(part+1)*width))
                out[f'{number}p{part:02d}_{suffix}']=sql.replace('__PROOF_GROUP_PAD__',f'{part:02d}').replace(
                    '__PROOF_ROSTER_UNION__',union)
            continue
        for part in range(KEY_SHARDS if is_key else 4):
            union=' UNION ALL '.join(f'SELECT * FROM os_keys_{p:02d} WHERE shard={part}' for p in range(4))
            rendered=sql.replace('__KEY_UNION_PARTITION__',union)
            rendered=rendered.replace('__KEY_SHARD_PAD__',f'{part:02d}').replace('__PART_PAD__',f'{part:02d}')
            rendered=rendered.replace('__PART__',str(part))
            out[f'{number}p{part:02d}_{suffix}']=rendered
    return sorted(out.items())


def execute(name,query,pins,prior):
    file=write_sql(ROOT/'sql',name,query)
    result=ROOT/'results'/f'{name}.json'
    if result.exists():
        check(any(r['purpose']==name and r['status']=='done' and r['sha256']==digest(file) for r in ledger(ROOT)),
              'Existing output has no matching receipt')
    else:
        run(ROOT,prior,file,extra_reads=pins,analysis_limit=CAP-RESERVE,cumulative_limit=200,
            storage_reserve=RESERVE,allow_temp_function=True)
    return read(result)


def main(end=99):
    os.umask(0o077)
    (ROOT/'sql').mkdir(parents=True,exist_ok=True)
    (ROOT/'results').mkdir(exist_ok=True)
    if not (ROOT/'cost-ledger.csv').exists():
        (ROOT/'cost-ledger.csv').write_text(HEADER+'\n')
    refs,pins=wire()
    prior=read(PILOT/'cost-summary.json')['cumulative_usd']
    check(prior+CAP<=200,'The run cap would exceed the available cumulative budget')
    save(ROOT/'inputs-before.json',pins)
    save(ROOT/'budget-plan.json',dict(prior_usd=prior,cumulative_limit_usd=200,analysis_cap_usd=CAP-RESERVE,
         storage_reserve_usd=RESERVE,round6_sha256=digest(ADAPTIVE/'replay-contract.json'),ai_calls=0))
    refs.update(candidates_union=' UNION ALL '.join(f'SELECT * FROM os_edges_{p:02d}' for p in range(EDGE_GROUPS)),
                merge_proof_union=' UNION ALL '.join(f'SELECT * FROM os_merge_proof_{p:02d}' for p in range(PROOF_GROUPS)))
    for name,query in stages(end):
        for key,val in refs.items():
            query=query.replace(f'__{key.upper()}__',val)
        actual=execute(name,query,pins,prior)
        if name=='14scope':
            check({k:int(actual[0][k]) for k in ('positions','provisional','held','inconsistent')}==
                  dict(positions=245510500,provisional=71404535,held=0,inconsistent=0),'Author scope changed')


def cost_receipt(*,filename='cost-summary.json'):
    pins=read(ROOT/'inputs-before.json')
    save(ROOT/'inputs-after.json',metadata(pins))
    def size(path):
        return int(show(ref_of(ROOT,path.stem).replace('.',':',1))['numBytes'])
    with ThreadPoolExecutor(max_workers=10) as pool:
        storage_bytes=sum(pool.map(size,(ROOT/'results').glob('*_temp.json')))
    billed=sum(int(x['billed'] or 0) for x in ledger(ROOT))
    analysis=billed*RATE/TIB
    storage=storage_bytes/GIB*.10/30
    prior=read(ROOT/'budget-plan.json')['prior_usd']
    check(analysis+storage<=CAP and prior+analysis+storage<=200,'Budget exceeded')
    receipt=dict(billed_bytes=billed,bigquery_analysis_estimated_usd=analysis,one_day_temporary_storage_usd=storage,
           incremental_estimated_usd=analysis+storage,cumulative_estimated_usd=prior+analysis+storage,
           remaining_usd=200-prior-analysis-storage,limit_usd=200,ai_calls=0)
    save(ROOT/filename,receipt)
    return receipt


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--end',type=int,default=99)
    main(parser.parse_args().end)
