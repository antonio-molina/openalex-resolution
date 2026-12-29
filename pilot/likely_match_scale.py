"""Build the unpublished corpus-wide likely-match overlay under a fresh $150 budget."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import subprocess

from .extract import GIB, HEADER, PROJECT, REGION, RATE, TIB, check, run
from .institution_extract import IMPORTER, WORK
from .profile_equilibrium import ref_of, round_path, ledger
from .provisional_seed_scale_udf import name_source
from .publish_2026 import digest, read, show
from .publish_equilibrium import ROOT as PUBLISHED
from .publish_replay import write_sql
from .publish_seed_promotions import metadata
from .scope_reconciliation import save

ROOT=Path('reports/likely-match-scale-2014-2026-01')
SQL=Path(__file__).with_name('likely_match_scale_sql')
CAP=150
ANALYSIS=140
STORAGE_RESERVE=6
RATE_STORAGE=.10


def configure():
    published=read(PUBLISHED/'release.json')
    manifest=published['manifest']
    check(manifest['state']=='validated' and manifest['reviewed_round']==29
          and manifest['importer_sha256']==digest(IMPORTER),'Published release or importer changed')
    check(subprocess.check_output(['gcloud','config','get-value','project'],text=True).strip()==PROJECT,
          'Unexpected cloud project')
    baseline=f"{PROJECT}.{manifest['release_id']}"
    expected=ref_of(round_path(29),'26applied_temp')
    working=show(expected.replace('.',':',1))
    check(working['location']==REGION and int(working['numRows'])==manifest['authorships'],
          'The validated round 29 feature snapshot is missing')
    pins={expected:{k:working[k] for k in ('etag','numRows','schema','expirationTime')}}
    for name,obj in read(PUBLISHED/'output-schema.json').items():
        if name in ('release_manifest','authorship_assignments','profile_redirects','provisional_redirects',
                    'work_versions','orcid_corrections','multiple_orcid_holds'):
            pins[f'{baseline}.{name}']=obj
    pins[WORK]=read(PUBLISHED/'inputs-after.json')[WORK]
    old=PUBLISHED.parent/'cross-id-scale-2014-2026-01'
    dictionary=ref_of(old,'15affiliation_dictionary_temp')
    receipt=read(old/'temporary-storage.json')['tables']['15affiliation_dictionary_temp']
    pins[dictionary]={k:receipt[k] for k in ('numRows','numBytes','expirationTime')}
    return manifest,dict(positions=expected,raw=WORK,release=baseline,aff_dict=dictionary),pins


def scoring_shards(stages):
    split=('28pair_claims_temp','29b_aff_specific_temp','30evidence_temp','31eligible_temp','32ranked_temp','33best_temp')
    names=('lm_claims','lm_aff_specific','lm_evidence','lm_eligible','lm_ranked','lm_best')
    partitioned=('lm_base_hits','lm_team_hits',*(f'lm_aff_hits{i}' for i in range(4)))
    earlier={name:text for name,text in sorted(stages.items()) if int(name[:2])<34 and name not in split}
    later={name:text for name,text in sorted(stages.items()) if int(name[:2])>=34}
    for shard in range(8):
        for stage in split:
            if stage not in stages:
                continue
            text=stages[stage]
            for name in names:
                text=text.replace(name,f'{name}_{shard}')
            for table in partitioned:
                text=text.replace(f'FROM {table}\n',f'FROM {table} WHERE shard={shard}\n')
                text=text.replace(f'FROM {table})',f'FROM {table} WHERE shard={shard})')
            earlier[f'{stage[:-5]}_s{shard}_temp']=text
        earlier[f'33report_s{shard}_temp']=f'''CREATE TEMP TABLE lm_reviews_{shard} AS
SELECT source,ARRAY_AGG(STRUCT(target,result,score,witness) ORDER BY
 (result IN ('effective_orcid','same_openalex_id','cross_openalex_id')) DESC,score DESC,target LIMIT 1)[OFFSET(0)] AS best
FROM lm_ranked_{shard} GROUP BY source
'''
    earlier['33consolidated_temp']='CREATE TEMP TABLE lm_best AS\n'+'\nUNION ALL\n'.join(
        f'SELECT * FROM lm_best_{shard}' for shard in range(8))+'\n'
    if '52decisions_temp' in later:
        text=later['52decisions_temp']
        start=text.index(' SELECT source,ARRAY_AGG')
        end=text.index('\n)',start)
        later['52decisions_temp']=text[:start]+'\n UNION ALL '.join(
            f'SELECT * FROM lm_reviews_{shard}' for shard in range(8))+text[end:]
    return earlier|later


def execute(end, partition_scores=False):
    os.umask(0o077)
    manifest,values,pins=configure()
    before=metadata(pins)
    (ROOT/'results').mkdir(mode=0o700,parents=True,exist_ok=True)
    (ROOT/'sql').mkdir(exist_ok=True)
    if not (ROOT/'cost-ledger.csv').exists():
        (ROOT/'cost-ledger.csv').write_text(HEADER+'\n')
    initial=ROOT/'inputs-before.json'
    if initial.exists():
        check(all(before.get(k)==v for k,v in read(initial).items()),'A prior stage input changed')
        complete=ROOT/'inputs-complete-before.json'
        if complete.exists() and read(complete)!=before:
            check(all(before.get(k)==v for k,v in read(complete).items()),'A complete input pin changed')
            save(ROOT/'inputs-review-before.json',before)
        else:
            save(complete,before)
    else:
        save(initial,before)
    save(ROOT/'budget-plan.json',dict(prior_estimated_usd=0,new_cumulative_limit=CAP,
        analysis_ceiling_usd=ANALYSIS,temporary_storage_reserve_usd=STORAGE_RESERVE,ai_calls=0))
    guard=name_source()+'\n'+(SQL/'name-guard.js').read_text()
    udf="CREATE TEMP FUNCTION likely_name_guard(payload STRING) RETURNS STRING LANGUAGE js AS r'''"+guard+"'''\n"
    typo=name_source()+'\n'+(SQL/'name-typo.js').read_text() if end>=30 else ''
    stages={'10start':'SELECT 1 AS session_ready\n','12name_udf':udf,
        '30z_typo_udf':"CREATE TEMP FUNCTION likely_typo(payload STRING) RETURNS STRING LANGUAGE js AS r'''"+typo+"'''\n"}
    stages.update({p.stem:p.read_text() for p in SQL.glob('*.sql') if int(p.stem[:2])<=end})
    manual=read(ROOT.parent/'established-subsets-01/review-constraints.json')
    values['manual']='['+','.join(f'STRUCT({json.dumps(a)} AS a,{json.dumps(b)} AS b)'
                               for item in manual for a,b in item['separate_pairs'])+']'
    ordered=scoring_shards(stages) if partition_scores else dict(sorted(stages.items()))
    for name,sql in ordered.items():
        if int(name[:2])>end:
            continue
        for key,value in values.items():
            sql=sql.replace(f'__{key.upper()}__',value)
        path=write_sql(ROOT/'sql',name,sql)
        if (ROOT/'results'/f'{name}.json').exists():
            check(any(x['purpose']==name and x['status']=='done' and x['sha256']==digest(path) for x in ledger(ROOT)),
                  'A saved stage lacks a matching query receipt')
        else:
            run(ROOT,0,path,extra_reads=pins,analysis_limit=ANALYSIS,cumulative_limit=CAP,
                storage_reserve=STORAGE_RESERVE,allow_temp_function=True)
    if end>=90:
        finalize(before,pins)


def finalize(before=None,pins=None):
    check((ROOT/'results/65witness_membership.json').exists(),'The draft has unfinished checks')
    if before is None or pins is None:
        _,_,pins=configure()
        expected=ROOT/'inputs-review-before.json'
        before=read(expected if expected.exists() else ROOT/'inputs-complete-before.json')
    after=metadata(pins)
    check(before==after,'A pinned source or published input changed')
    save(ROOT/'inputs-after.json',after)
    billed=sum(int(x['billed'] or 0) for x in ledger(ROOT))

    def size(path):
        return int(show(ref_of(ROOT,path.stem).replace('.',':',1))['numBytes'])

    with ThreadPoolExecutor(max_workers=8) as pool:
        stored=sum(pool.map(size,(ROOT/'results').glob('*_temp.json')))
    analysis=billed*RATE/TIB
    storage=stored/GIB*RATE_STORAGE/30
    if storage>STORAGE_RESERVE:
        save(ROOT/'budget-storage-reconciliation.json',dict(original_storage_reserve_usd=STORAGE_RESERVE,
            reconciled_one_day_storage_usd=storage,available_after_analysis_usd=CAP-analysis,
            authorized_total_cap_usd=CAP))
    check(analysis+storage<=CAP,'Scale budget exceeded')
    save(ROOT/'cost-summary.json',dict(billed_bytes=billed,bigquery_analysis_estimated_usd=analysis,
        logical_bytes=stored,one_day_temporary_storage_usd=storage,incremental_estimated_usd=analysis+storage,
        cumulative_estimated_usd=analysis+storage,remaining_usd=CAP-analysis-storage,limit_usd=CAP,vertex_ai_calls=0))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--end',type=int,default=99)
    parser.add_argument('--partition-scores',action='store_true')
    parser.add_argument('--finalize-only',action='store_true')
    args=parser.parse_args()
    if args.finalize_only:
        finalize()
    else:
        execute(args.end,args.partition_scores)
