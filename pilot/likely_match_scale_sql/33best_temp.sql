CREATE TEMP TABLE lm_best AS
SELECT source,ARRAY_AGG(
 STRUCT(target,target_n,target_state,source_n,source_state,source_account,target_account,
  result,score,same_id,same_account,team,aff,common_topic,common_subfield,close_years,witness,
  broadest_posting,name_refs)
 ORDER BY score DESC,target_n DESC,target LIMIT 3) AS choices
FROM lm_ranked WHERE result IN ('effective_orcid','same_openalex_id','cross_openalex_id')
GROUP BY source
