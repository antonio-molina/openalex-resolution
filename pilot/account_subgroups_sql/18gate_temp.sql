CREATE TEMP TABLE indexed_gate AS
SELECT f.account,f.cohort,f.stratum,f.refs,f.positions,f.provisionals,f.established,
 SUM(h.n) AS history_positions,
 CASE WHEN f.provisionals=0 THEN 'no_provisional_profile'
      WHEN f.refs<2 THEN 'single_live_profile'
      WHEN f.refs>3072 OR f.positions>4096 THEN 'raised_account_bound'
      WHEN f.guarded>0 THEN 'account_has_held_or_repeated_posting'
      WHEN COUNTIF(h.ref IS NULL OR h.states!=1 OR h.state!=p.state)>0 THEN 'inconsistent_profile_state'
      WHEN COUNTIF(h.protected)>0 THEN 'account_has_held_profile'
      WHEN COUNTIF(h.accounts!=1)>0 THEN 'account_touches_conflicting_profile'
      WHEN COUNTIF(h.repeated)>0 THEN 'account_has_repeated_profile_history'
      WHEN COUNTIF(h.n>128)>0 THEN 'incomplete_profile_history'
      WHEN SUM(h.n)>12288 THEN 'account_history_bound'
      ELSE 'score' END AS status
FROM indexed_frame f LEFT JOIN indexed_postings p USING(account) LEFT JOIN indexed_histories h USING(ref)
GROUP BY f.account,f.cohort,f.stratum,f.refs,f.positions,f.provisionals,f.established,f.guarded
