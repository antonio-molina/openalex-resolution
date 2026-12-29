CREATE TEMP TABLE indexed_gate AS
SELECT f.account,f.refs,f.positions,f.provisionals,f.established,
  SUM(h.n) AS history_positions,
  CASE WHEN COUNTIF(h.ref IS NULL OR h.states!=1 OR h.state!=p.state)>0 THEN 'inconsistent_profile_state'
       WHEN COUNTIF(h.protected)>0 THEN 'account_has_held_profile'
       WHEN COUNTIF(h.accounts!=1)>0 THEN 'account_touches_conflicting_profile'
       WHEN COUNTIF(h.n>128)>0 THEN 'incomplete_profile_history'
       WHEN SUM(h.n)>4096 THEN 'account_history_bound'
       ELSE 'score' END AS status
FROM indexed_frame f JOIN indexed_postings p USING(account) LEFT JOIN indexed_histories h USING(ref)
WHERE f.provisionals>0 AND f.refs BETWEEN 2 AND 128 AND f.positions<=1024 AND f.guarded=0
GROUP BY f.account,f.refs,f.positions,f.provisionals,f.established
