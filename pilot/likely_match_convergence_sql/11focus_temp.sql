CREATE TEMP TABLE lm_focus AS
WITH active AS (
 SELECT profile_ref AS ref,ANY_VALUE(profile_state) AS state,COUNT(*) AS bylines
 FROM `__PREVIOUS_POSITIONS__` GROUP BY profile_ref
)
SELECT a.ref,a.state,a.bylines,d.outcome IN ('competing_route_has_no_safe_root','direct_bridge_blocked',
 'indistinguishable_candidates','root_conflicts_with_profile') AS competing
FROM active a LEFT JOIN `__PREVIOUS_DECISIONS__` d USING(ref)
WHERE a.state='provisional' OR d.outcome IN ('competing_route_has_no_safe_root','direct_bridge_blocked',
 'indistinguishable_candidates','root_conflicts_with_profile')
