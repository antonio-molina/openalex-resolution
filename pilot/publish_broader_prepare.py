"""Build the publication overlay from the audited, frozen rounds."""
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .extract import HEADER, REGION, bq, check, run
from .likely_match_convergence import ROOT as CONVERGENCE
from .profile_adaptive import ROOT as ADAPTIVE
from .profile_broader_scale import ROOT as REVIEW
from .profile_equilibrium import ledger, ref_of
from .profile_outward_scale import ROOT as OUTWARD
from .publish_2026 import digest, read, show
from .publish_replay import write_sql
from .scope_reconciliation import save

ROOT=Path('reports/publish-broader-round10-2014-2026-v1')
PREP=ROOT/'prepare'
CAP=20
RESERVE=8
DEST='openalex_resolution_sept26_broader_round10_2014_2026_v1'
SQL=Path(__file__).with_name('publish_broader_sql')


def wire():
    check(bq('show','singular-ally-404614:openalex_sept26').returncode==0,
          'Verify the Scitility Cloud CLI account')
    refs={key:ref_of(source,step) for key,(source,step) in dict(
        conv_final=(CONVERGENCE,'45final_temp'),conv_routes=(CONVERGENCE,'44routes_temp'),
        outward_final=(OUTWARD,'42final_temp'),outward_attach=(OUTWARD,'40attachments_temp'),
        outward_merges=(OUTWARD,'31merges_temp'),outward_retired=(OUTWARD,'45retired_temp'),
        adapt_base=(ADAPTIVE,'11base_temp'),adapt_routes=(ADAPTIVE,'84checkpoint_routes_temp'),
        adapt_map=(ADAPTIVE,'85checkpoint_map_temp'),broad_final=(REVIEW,'42final_temp'),
        broad_attach=(REVIEW,'40attachments_temp'),broad_merges=(REVIEW,'31merges_temp'),
        broad_retired=(REVIEW,'45retired_temp'),
    ).items()}
    for n in range(8,11):
        prefix=62+n
        for key,stage in {'base':'base','whole':'whole_transport','exact':'attachment_transport',
                          'retired':'redirect_transport','final':'final'}.items():
            refs[f'{key}{n}']=ref_of(REVIEW,f'{prefix}_{stage}_temp')
    def inspect(ref):
        info=show(ref.replace('.',':',1))
        check(info['location']==REGION and info['type']=='TABLE','Unexpected replay source metadata')
        return ref,{key:info[key] for key in ('etag','schema','numRows','expirationTime')}
    with ThreadPoolExecutor(max_workers=8) as pool:
        pins=dict(pool.map(inspect,refs.values()))
    verified=read(REVIEW/'local-replay-audit.json')
    check(verified['rounds']==[7,8,9,10] and verified['final_bylines']==245510500
          and int(pins[refs['final10']]['numRows'])==verified['final_bylines'],'Draft scope mismatch')
    save(PREP/'inputs-before.json',pins)
    save(PREP/'source-refs.json',refs)
    return refs,pins


def adaptive_last():
    stages=['start AS (SELECT source,source AS target FROM `__ADAPT_MAP__`)']
    previous='start'
    for n in range(1,7):
        name=f'r{n}'
        last_fields='d.rule,d.explanation,d.proof_json,d.phase' if n==1 else (
            'COALESCE(d.rule,p.rule) AS rule,COALESCE(d.explanation,p.explanation) AS explanation,'
            'COALESCE(d.proof_json,p.proof_json) AS proof_json,COALESCE(d.phase,p.phase) AS phase')
        stages.append(f"""{name} AS (
 SELECT p.source,COALESCE(d.b,p.target) AS target,{last_fields}
 FROM {previous} p LEFT JOIN (SELECT a,b,rule,explanation,TO_JSON_STRING(x) AS proof_json,iteration+2 AS phase
 FROM `__ADAPT_ROUTES__` x WHERE iteration={n}) d ON d.a=p.target
)""")
        previous=name
    return 'CREATE TEMP TABLE bp_adaptive_last AS\nWITH '+',\n'.join(stages)+'\nSELECT * FROM r6'


def redirects():
    generations=[('SELECT source,target FROM `__CONV_ROUTES__`','conv'),
                 ('SELECT source,target FROM `__OUTWARD_RETIRED__`','outward'),
                 ('SELECT source,target FROM `__ADAPT_MAP__`','adaptive'),
                 ('SELECT source,target FROM `__BROAD_RETIRED__`','broader')]
    generations.extend((f'SELECT source,target FROM `__RETIRED{n}__`',f'round{n}') for n in range(8,11))
    stages=[]
    for i,(query,tag) in enumerate(generations):
        stages.append(f"""delta{i} AS (SELECT d.*, '{tag}' AS generation FROM ({query}) d)""")
        if i==0:
            stages.append('full0 AS (SELECT * FROM delta0)')
        else:
            stages.append(f"""full{i} AS (
 SELECT p.source,COALESCE(q.target,p.target) AS target,p.generation
 FROM full{i-1} p LEFT JOIN delta{i} q ON q.source=p.target
 UNION ALL SELECT * FROM delta{i}
)""")
    return ('CREATE TEMP TABLE bp_route_delta AS\nWITH '+',\n'.join(stages)
            +'\nSELECT source AS previous_ref,target AS profile_ref,generation FROM full6')


def follow_event(n):
    return f"""CREATE TEMP TABLE bp_events{n} AS
SELECT p.w,p.k,p.ts,p.ref AS source,COALESCE(a.target,m.target) AS target,
 IF(a.source IS NOT NULL OR m.target IS NOT NULL AND dest.state='grouped','grouped',p.state) AS state,
 COALESCE(a.rule,m.rule) AS rule,COALESCE(a.explanation,m.explanation) AS explanation,
 CASE WHEN a.source IS NOT NULL THEN TO_JSON_STRING(a) ELSE TO_JSON_STRING(m) END AS proof_json,
 {n+2} AS phase
FROM `__BASE{n}__` p
LEFT JOIN `__WHOLE{n}__` m ON m.source=p.ref
LEFT JOIN `__EXACT{n}__` a ON a.w=p.w AND a.k=p.k AND a.source_updated_at_us=UNIX_MICROS(p.ts)
JOIN `__FINAL{n}__` dest ON dest.w=p.w AND dest.k=p.k AND dest.ts=p.ts
WHERE a.source IS NOT NULL OR m.source IS NOT NULL"""


def main():
    os.umask(0o077)
    (PREP/'sql').mkdir(parents=True,exist_ok=True)
    (PREP/'results').mkdir(exist_ok=True)
    if not (PREP/'cost-ledger.csv').exists():
        (PREP/'cost-ledger.csv').write_text(HEADER+'\n')
    refs,pins=wire()
    prior=read(REVIEW/'cost-summary.json')['cumulative_estimated_usd']
    save(ROOT/'budget-plan.json',dict(prior_estimated_usd=prior,cumulative_limit_usd=200,
         preparation_analysis_cap_usd=CAP,publication_analysis_cap_usd=26,
         first_month_storage_reserve_usd=12,approved_replay_sha256=digest(REVIEW/'followup-replay.json'),ai_calls=0))
    plan={
        '10start':'SELECT 1 AS session_ready','12adaptive_last_temp':adaptive_last(),
        '15redirects_temp':redirects(),
        **{f'2{n-8}_events{n}_temp':follow_event(n) for n in range(8,11)},
    }
    plan.update({p.stem:p.read_text() for p in SQL.glob('[12]*.sql') if '_study_' not in p.stem})
    for name,query in sorted(plan.items()):
        for key,value in refs.items():
            query=query.replace(f'__{key.upper()}__',value)
        file=write_sql(PREP/'sql',name,query)
        receipt=PREP/'results'/f'{name}.json'
        if receipt.exists():
            check(any(x['purpose']==name and x['status']=='done' and x['sha256']==digest(file) for x in ledger(PREP)),
                  'A prepared replay table changed')
        else:
            run(PREP,prior,file,extra_reads=pins,analysis_limit=CAP,cumulative_limit=200,storage_reserve=RESERVE)
    features=ref_of(OUTWARD,'12features_temp')
    f=show(features.replace('.',':',1))
    check(f['location']==REGION and int(f['numRows'])==245510500,'Unfrozen study feature scope')
    feature_pin={key:f[key] for key in ('etag','schema','numRows','expirationTime')}
    save(PREP/'study-feature-pin.json',{features:feature_pin})
    for name in ('28_study_profile_signals_temp','29_study_counts'):
        text=(SQL/f'{name}.sql').read_text().replace('__FEATURES__',features).replace('__FINAL10__',refs['final10'])
        file=write_sql(PREP/'sql',name,text)
        result=PREP/'results'/f'{name}.json'
        if result.exists():
            check(any(x['purpose']==name and x['status']=='done' and x['sha256']==digest(file) for x in ledger(PREP)),
                  'The study receipt changed')
        else:
            run(PREP,prior,file,extra_reads=pins|{features:feature_pin},analysis_limit=CAP,cumulative_limit=200,storage_reserve=RESERVE)


if __name__=='__main__':
    main()
