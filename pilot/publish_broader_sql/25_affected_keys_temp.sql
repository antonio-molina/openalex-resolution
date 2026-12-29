CREATE TEMP TABLE bp_affected_keys AS
WITH affected AS (
 SELECT DISTINCT previous_ref AS ref FROM bp_assignment_delta UNION DISTINCT
 SELECT DISTINCT profile_ref FROM bp_assignment_delta
)
SELECT p.w,p.k,p.ts,p.profile_ref,p.state AS profile_state,p.account,p.held
FROM `__FINAL10__` p JOIN affected a ON p.profile_ref=a.ref
