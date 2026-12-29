"""Reconcile the fixed pilot overlay without writing it to a release."""
import json

from .extract import RATE, TIB, check, run
from .likely_match_extract import ROOT
from .likely_match_score import key, records
from .profile_equilibrium import ledger
from .publish_2026 import digest, read
from .publish_replay import write_sql
from .scope_reconciliation import save


def main():
    before=read(ROOT/'cost-summary.json')
    budget=read(ROOT/'budget-plan.json')
    overlay=read(ROOT/'assignment-overlay.json')
    check(overlay and len(overlay)<1000,'Pilot overlay exceeds the audit batch limit')
    position_rows=',\n'.join(
        f"STRUCT({w} AS w,{k} AS k,TIMESTAMP({json.dumps(t)}) AS ts,"
        f"{json.dumps(d['old_ref'])} AS old_ref,{json.dumps(d['new_ref'])} AS new_ref,"
        f"{json.dumps(d['state'])} AS new_state)" for d in overlay for w,k,t in [d['position']])
    sql=f"""WITH delta AS (
 SELECT * FROM UNNEST([{position_rows}])
), affected AS (
 SELECT old_ref AS ref FROM delta UNION DISTINCT SELECT new_ref FROM delta
), baseline AS (
 SELECT p.w,p.k,p.ts,p.ref,p.state,p.account FROM likely_members p JOIN affected a USING(ref)
), changed AS (
 SELECT b.w,b.k,b.ts,COALESCE(d.new_ref,b.ref) AS ref,COALESCE(d.new_state,b.state) AS state,
   b.account,b.ref AS old_ref,b.state AS old_state,d.old_ref IS NOT NULL AS applied
 FROM baseline b LEFT JOIN delta d ON d.old_ref=b.ref AND d.w=b.w AND d.k=b.k AND d.ts=b.ts
), profiles AS (
 SELECT ref,COUNT(*) AS n,COUNT(DISTINCT w) AS works,COUNT(DISTINCT account) AS accounts,
   COUNT(DISTINCT state) AS states FROM changed GROUP BY ref
), previous AS (
 SELECT COUNT(DISTINCT ref) AS profiles,COUNT(*) AS bylines FROM baseline
)
SELECT (SELECT profiles FROM previous) AS previous_profiles,COUNT(*) AS current_profiles,
 (SELECT bylines FROM previous) AS previous_bylines,SUM(n) AS current_bylines,
 COUNTIF(n>works) AS repeated_work_profiles,COUNTIF(accounts>1) AS multiple_account_profiles,
 COUNTIF(states>1) AS mixed_status_profiles,
 (SELECT COUNTIF(applied) FROM changed) AS applied_positions,
 (SELECT COUNTIF(old_ref!=ref) FROM changed) AS moved_positions,
 (SELECT COUNTIF(old_state='grouped_on_hold' AND state!='grouped_on_hold') FROM changed) AS holds_lifted
FROM profiles
"""
    name='24overlay_integrity'
    path=write_sql(ROOT/'sql',name,sql)
    receipt=ROOT/'results'/f'{name}.json'
    if not receipt.exists():
        run(ROOT,budget['prior_estimated_usd'],path,analysis_limit=budget['pilot_analysis_cap_usd'],
            cumulative_limit=budget['cumulative_cap_usd'],storage_reserve=budget['temporary_storage_reserve_usd'])
    check(any(r['purpose']==name and r['status']=='done' and r['sha256']==digest(path) for r in ledger(ROOT)),
          'Overlay audit lacks a matching SQL receipt')
    result={k:int(v) for k,v in read(receipt)[0].items()}
    metrics=read(ROOT/'pilot-metrics.json')
    original={key(row):row['state'] for row in records('19details')}
    lifted=sum(original[tuple(row['position'])]=='grouped_on_hold' and row['state']!='grouped_on_hold'
               for row in overlay)
    check(lifted>=metrics['hold_bylines_reconsidered'],'A sampled legacy hold stayed active')
    check(result['previous_profiles']-result['current_profiles']==metrics['net_profiles_retired']
          and result['previous_bylines']==result['current_bylines']
          and result['applied_positions']==metrics['assignment_changes']
          and result['moved_positions']==metrics['byline_moves']
          and result['holds_lifted']==lifted
          and not result['repeated_work_profiles'] and not result['multiple_account_profiles'],
          f'The local overlay failed BigQuery integrity checks: {result}')
    save(ROOT/'overlay-audit.json',result)
    charged=sum(int(r['billed'] or 0) for r in ledger(ROOT))
    analysis=charged*RATE/TIB
    incremental=analysis+before['one_day_storage_estimated_usd']
    cumulative=budget['prior_estimated_usd']+incremental
    save(ROOT/'audited-cost-summary.json',dict(before,billed_bytes=charged,sql_estimated_usd=analysis,
        incremental_estimated_usd=incremental,cumulative_estimated_usd=cumulative,
        remaining_usd=budget['cumulative_cap_usd']-cumulative))
    print(result,flush=True)


if __name__=='__main__':
    main()
