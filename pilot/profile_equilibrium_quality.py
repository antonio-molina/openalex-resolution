"""Audit final working identities on previously verified exact research controls."""
from collections import Counter
from datetime import datetime
import json
from pathlib import Path

from .extract import RATE, TIB, check
from .orcid_review import doi
from .profile_equilibrium import ROOT, LIMIT, ref_of, round_path
from .publish_2026 import query, read
from .publish_replay import write_sql
from .scope_reconciliation import save


def timestamp_key(value):
    return datetime.fromisoformat(value.replace('Z','+00:00')).isoformat(timespec='microseconds')


def position(row):
    return (int(row['work_id'].rsplit('/W',1)[1]),int(row['author_offset']),
            timestamp_key(row['source_updated_at']))


def controls():
    recheck=Path('reports/cross-id-context-recheck-01')
    labels={}
    for item in read(recheck/'independent-labels-extended.json'):
        for c in item['comparisons']:
            if c['verdict'] in ('verified_match','verified_mismatch'):
                labels[item['case_id'],item['arm'],doi(c['left']),doi(c['right'])]=c['verdict']
    treated={}
    for row in read(recheck/'verification-pairs.json'):
        left,right=row['a'],row['b']
        label=labels.get((row['case_id'],row['arm'],doi(left['doi']),doi(right['doi'])))
        if label:
            treated[tuple(sorted((position(left),position(right))))]=(label,'cross_id_independent_review')
    competing=Path('reports/competing-profile-broader-holdout-01')
    observed={r['case']['case_id']:r['case'] for r in read(competing/'selected-cases.json')}
    for row in read(competing/'independent-labels.json'):
        verified=[v for _,v in sorted(row['profile_bindings'].items()) if v]
        if len(verified)>=2 and row['verified_profile_match']:
            pair=tuple(sorted((position(verified[0][0]),position(verified[1][0]))))
            treated[pair]=('verified_match','competing_profile_independent_holdout')
        if verified and row['verified_incoming_match'] and row['case_id'] in observed:
            pair=tuple(sorted((position(observed[row['case_id']]),position(verified[0][0]))))
            treated[pair]=('verified_match','competing_profile_independent_incoming')
    for item in read(Path('reports/competing-profile-broader-holdout-01/negative-controls.json')):
        left,right=item['works']
        treated[tuple(sorted((position(left),position(right))))]=('verified_mismatch','preserved_distinct_coauthor_positions')
    return [{'left':left,'right':right,'verdict':label,'source':source}
            for (left,right),(label,source) in sorted(treated.items())]


def main():
    stop=read(ROOT/'stop.json')
    latest=read(round_path(stop['last_completed_round'])/'snapshot.json')
    before=ref_of(round_path(0),'15applied_temp')
    after=ref_of(round_path(latest.get('positions_round',0)),latest.get('positions_stage','15applied_temp'))
    cases=controls()
    check(len(cases)>=2,'Expected prior verified identity controls')
    points=sorted({tuple(c[endpoint]) for c in cases for endpoint in ('left','right')})
    values=','.join(f'STRUCT({w} AS w,{k} AS k,TIMESTAMP({json.dumps(t)}) AS ts)' for w,k,t in points)
    root=ROOT/'quality-audit'
    (root/'results').mkdir(mode=0o700,parents=True,exist_ok=True)
    (root/'publication-ledger.jsonl').touch(exist_ok=True)
    save(root/'input-labels.json',cases)
    unavailable=[]
    for name in ('baseline','final'):
        ref=before if name=='baseline' else after
        if not (root/'results'/f'{name}.json').exists():
            # The guarded query utility already incorporates earlier charges in this ledger.
            cap=LIMIT-stop['cumulative_estimated_usd']
            sql=f"""WITH selected AS (SELECT * FROM UNNEST([{values}]))
SELECT TO_JSON_STRING(STRUCT(p.w,p.k,p.ts,p.ref,p.state,p.held)) AS payload
FROM selected q JOIN `{ref}` p USING(w,k,ts)
ORDER BY p.w,p.k,p.ts
"""
            path=write_sql(root,name,sql)
            try:
                query(root,name,path,destination='openalex_resolution_sept26_cross_id_2014_2026_v1',
                    prior=stop['cumulative_estimated_usd'],analysis_limit=cap,cumulative_limit=LIMIT,
                    reserve=0,extra_reads=[ref])
            except RuntimeError as err:
                if str(err)!='Analysis budget gate':
                    raise
                unavailable.append(name)
    values={}
    for name in ('baseline','final'):
        if name in unavailable:
            continue
        rows=[json.loads(row['payload']) for row in read(root/'results'/f'{name}.json')]
        values[name]={(row['w'],row['k'],timestamp_key(row['ts'])):row for row in rows}
        check(len(values[name])==len(rows),'Control lookup returned duplicate positions')
    structural={}
    for name in ('baseline','final'):
        stage=f'{name}_structural'
        ref=before if name=='baseline' else after
        path_result=root/'results'/f'{stage}.json'
        if not path_result.exists():
            sql=f"""WITH per_profile AS (
  SELECT ref,COUNT(*) AS n,COUNT(DISTINCT w) AS works,COUNT(DISTINCT account) AS accounts,
   COUNT(DISTINCT state) AS states
  FROM `{ref}` GROUP BY ref
)
SELECT COUNT(*) AS profiles,SUM(n) AS bylines,COUNTIF(n>works) AS repeated_work_profiles,
 COUNTIF(accounts>1) AS multiple_account_profiles,COUNTIF(states>1) AS mixed_state_profiles,
 COUNTIF(n=1) AS singleton_profiles FROM per_profile
"""
            path=write_sql(root,stage,sql)
            try:
                query(root,stage,path,destination='openalex_resolution_sept26_cross_id_2014_2026_v1',
                    prior=stop['cumulative_estimated_usd'],analysis_limit=LIMIT-stop['cumulative_estimated_usd'],
                    cumulative_limit=LIMIT,reserve=0,extra_reads=[ref])
            except RuntimeError as err:
                if str(err)!='Analysis budget gate':
                    raise
                unavailable.append(stage)
                continue
        structural[name]={k:int(v) for k,v in read(path_result)[0].items()}

    assessed=[]
    for c in cases:
        row=dict(c)
        for label in ('baseline','final'):
            row[label]='unavailable'
        for label,table in values.items():
            a,b=(table.get(tuple(c[side])) for side in ('left','right'))
            row[label]='same' if a and b and a['ref']==b['ref'] else 'different' if a and b else 'out_of_scope'
            if a and b:
                row[label+'_refs']=[a['ref'],b['ref']]
        assessed.append(row)
    save(root/'decisions.json',assessed)
    history=[json.loads(line) for line in (root/'publication-ledger.jsonl').read_text().splitlines()]
    billed=sum(i['billed_bytes'] for i in history if i['event']=='query_actual')
    total=stop['cumulative_estimated_usd']+billed*RATE/TIB
    counts=Counter(c['verdict']+' '+c['baseline']+' -> '+c['final'] for c in assessed)
    compared=[c for c in assessed if {c['baseline'],c['final']}<={'same','different'}]
    negatives=[c for c in compared if c['verdict']=='verified_mismatch']
    quality=dict(controls=len(cases),controls_compared=len(compared),negative_controls_compared=len(negatives),
                 outcomes=dict(counts),unavailable_under_cap=unavailable,
                 new_verified_negative_merges=sum(c['baseline']=='different' and c['final']=='same'
                                                  for c in negatives) if negatives else None,
                 structural=structural,
                 structural_increases={key:structural['final'][key]-structural['baseline'][key]
                  for key in ('repeated_work_profiles','multiple_account_profiles','mixed_state_profiles')
                  if set(structural)=={'baseline','final'}},
                 examined_profiles=latest['profiles'],last_round=latest['round'],billed_bytes=billed,
                 estimated_usd=billed*RATE/TIB,cumulative_estimated_usd=total,remaining_usd=LIMIT-total)
    save(root/'summary.json',quality)
    print(quality)


if __name__=='__main__':
    main()
