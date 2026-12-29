CREATE TEMP TABLE po_ranked AS
WITH named AS (
 SELECT *, CASE WHEN block=ablock AND ARRAY_LENGTH(REGEXP_EXTRACT_ALL(block,r'[\p{L}]{2,}'))>=2
   THEN 'compatible' ELSE likely_name_guard(TO_JSON_STRING(STRUCT([block] AS a,[ablock] AS b))) END AS name_result
 FROM po_hits WHERE block IS NOT NULL AND ablock IS NOT NULL
), grouped AS (
 SELECT w,k,ts,source,target,COUNT(DISTINCT apaper) AS retrieved_papers,
  COUNT(DISTINCT IF(name_result='compatible' AND (ARRAY_LENGTH(aff)>0 OR ARRAY_LENGTH(team)>0),apaper,NULL)) AS context_papers,
  COUNT(DISTINCT IF(name_result='compatible' AND ARRAY_LENGTH(team)>0,apaper,NULL)) AS team_papers,
  COUNT(DISTINCT IF(name_result='compatible' AND ARRAY_LENGTH(aff)>0,apaper,NULL)) AS aff_papers,
  LOGICAL_OR(name_result='compatible' AND same_account) AS account_evidence,
  LOGICAL_OR(name_result='compatible' AND same_id AND (ARRAY_LENGTH(team)>0 OR ARRAY_LENGTH(aff)>0)) AS seed_context,
  LOGICAL_OR(name_result='compatible' AND common_subfield AND close_years AND ARRAY_LENGTH(aff)>0) AS aff_context,
  LOGICAL_OR(name_result='compatible' AND common_topic) AS supporting_topic,
  LOGICAL_OR(name_result='compatible') AS compatible_name,
  ARRAY_AGG(STRUCT(aw AS w,ak AS k,ats AS ts,apaper AS paper,original_ref,aff,team,ablock AS block)
    ORDER BY (name_result='compatible') DESC,same_account DESC,same_id DESC,ARRAY_LENGTH(team) DESC,
     ARRAY_LENGTH(aff) DESC,common_topic DESC,close_years DESC,aw DESC,ak LIMIT 4) AS witnesses
 FROM named GROUP BY w,k,ts,source,target
), rated AS (
 SELECT *,CASE WHEN account_evidence THEN 'same_effective_orcid'
     WHEN seed_context THEN 'openalex_id_with_context'
     WHEN context_papers>=2 AND (team_papers>=1 OR (aff_papers>=2 AND aff_context)) THEN 'cross_id_context'
     WHEN compatible_name THEN 'insufficient_context'
     ELSE 'insufficient_name_alignment' END AS rule
 FROM grouped
), scored AS (
 SELECT *,CASE rule WHEN 'same_effective_orcid' THEN 100 WHEN 'openalex_id_with_context' THEN 20
    WHEN 'cross_id_context' THEN 20 ELSE 0 END
   +3*LEAST(2,team_papers)+2*LEAST(2,aff_papers)+LEAST(2,context_papers)+CAST(supporting_topic AS INT64) AS score
 FROM rated
), ranked AS (
 SELECT *,COUNT(*) OVER(PARTITION BY w,k,ts) AS candidate_count,
  COUNTIF(rule IN ('same_effective_orcid','openalex_id_with_context','cross_id_context'))
    OVER(PARTITION BY w,k,ts) AS supported_count,
  ROW_NUMBER() OVER(PARTITION BY w,k,ts ORDER BY score DESC,target) AS rank
 FROM scored
)
SELECT * FROM ranked WHERE rank<=12
