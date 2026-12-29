CREATE TEMP TABLE lm_cluster_names AS
SELECT target,names,
 CASE WHEN names>24 THEN 'name_history_bound'
      WHEN names=1 THEN 'compatible'
      ELSE likely_name_guard(TO_JSON_STRING(STRUCT(variants AS a,variants AS b))) END AS result
FROM lm_all_names
