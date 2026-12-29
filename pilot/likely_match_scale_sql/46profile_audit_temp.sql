CREATE TEMP TABLE lm_final_profiles AS
SELECT profile_ref,COUNT(*) AS n,COUNT(DISTINCT w) AS works,COUNT(DISTINCT account) AS accounts,
 COUNT(DISTINCT profile_state) AS states,ANY_VALUE(profile_state) AS state,
 COUNTIF(previous_ref!=profile_ref) AS moved, COUNTIF(held) AS legacy_protected,
 COUNT(DISTINCT IF(merged,node,NULL)) AS merged_nodes
FROM lm_final GROUP BY profile_ref
