CREATE TEMP TABLE bp_targeted AS
WITH current_routes AS (
 SELECT COALESCE(a.target,e.a) AS a,COALESCE(b.target,e.b) AS b,
   e.best,e.constraint_result
 FROM `__OLD_EDGES__` e LEFT JOIN `__MAP__` a ON a.source=e.a LEFT JOIN `__MAP__` b ON b.source=e.b
), current_profiles AS (
 SELECT e.*,a.state AS left_state,b.state AS right_state,
   COUNT(*) OVER(PARTITION BY e.a) AS candidates
 FROM current_routes e JOIN `__PROFILES__` a ON a.ref=e.a JOIN `__PROFILES__` b ON b.ref=e.b
 WHERE e.a!=e.b AND a.state='provisional' AND b.state='grouped'
), account_cases AS (
 SELECT e.*,
   CASE WHEN e.constraint_result='eligible' THEN 'eligible_orcid_control' ELSE 'account_history_recheck' END AS stratum
 FROM current_profiles e WHERE e.best.strength=100
 QUALIFY ROW_NUMBER() OVER(PARTITION BY stratum ORDER BY
   FARM_FINGERPRINT(CONCAT(e.a,e.b,e.best.aw,e.best.ak)),e.best.aw,e.best.ak)<=36
), competition AS (
 SELECT e.*,'competing_established' AS stratum FROM current_profiles e
 WHERE e.candidates>1 AND e.constraint_result='eligible'
 QUALIFY ROW_NUMBER() OVER(ORDER BY FARM_FINGERPRINT(CONCAT(e.a,e.b,e.best.aw,e.best.ak)),e.best.aw,e.best.ak)<=40
)
SELECT best.aw AS w,best.ak AS k,best.ats AS ts,a AS ref,stratum FROM account_cases
UNION ALL SELECT best.aw,best.ak,best.ats,a,stratum FROM competition
