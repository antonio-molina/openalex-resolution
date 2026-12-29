CREATE TEMP TABLE lm_ranked AS
WITH evaluated AS (
 SELECT *,
 CASE
  WHEN constraint_result!='eligible' THEN constraint_result
  WHEN names_result='conflict' THEN 'incompatible_full_names'
  WHEN names_result!='compatible' AND NOT (
    (same_account OR (same_id AND (aff OR team)) OR (aff AND team))
    AND likely_typo(TO_JSON_STRING(STRUCT(witness.l.block AS a,witness.r.block AS b)))='near'
  ) THEN 'insufficient_name_alignment'
  WHEN REGEXP_CONTAINS(witness.l.block,r'\b(consortium|committee|collaboration|study group|investigators|task force|network|working group)\b')
    AND NOT same_account THEN 'collective_name'
  WHEN same_account THEN 'effective_orcid'
  WHEN same_id AND (name_refs<=40 OR aff OR team OR (close_years AND common_subfield AND name_refs<=120))
    THEN 'same_openalex_id'
  WHEN team OR (specific_aff AND (name_refs<=20 OR (close_years AND common_subfield))) OR (aff_subfield AND close_years AND name_refs<=40)
    OR (aff AND close_years AND common_subfield AND name_refs<=20) THEN 'cross_openalex_id'
  ELSE 'insufficient_distinctive_context'
 END AS result,
 12*CAST(same_account AS INT64)+4*CAST(same_id AS INT64)+2
  +CASE WHEN specific_aff THEN 3 WHEN aff THEN 2 ELSE 0 END+3*CAST(team AS INT64)
  +CASE WHEN common_topic THEN 2 WHEN common_subfield THEN 1 ELSE 0 END
  +CAST(close_years AS INT64)+CAST(name_refs<=12 AS INT64) AS score
 FROM lm_eligible
)
SELECT * FROM evaluated
QUALIFY ROW_NUMBER() OVER(PARTITION BY source,result IN ('effective_orcid','same_openalex_id','cross_openalex_id')
 ORDER BY score DESC,target_n DESC,target)
 <= IF(result IN ('effective_orcid','same_openalex_id','cross_openalex_id'),6,1)
