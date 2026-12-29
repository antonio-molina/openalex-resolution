CREATE TEMP TABLE lm_remap AS
SELECT a.previous_ref,COALESCE(b.profile_ref,a.profile_ref) AS profile_ref
FROM `__FIRST_ROUTES__` a LEFT JOIN `__ACTIVE_ROUTES__` b ON a.profile_ref=b.previous_ref
UNION ALL SELECT previous_ref,profile_ref FROM `__ACTIVE_ROUTES__`
