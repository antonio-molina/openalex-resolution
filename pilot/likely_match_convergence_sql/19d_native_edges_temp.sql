CREATE TEMP TABLE lm_native_edges AS
WITH observed AS (
 SELECT s.ref AS source,a.ref AS target,a.n AS target_n,a.state AS target_state,a.account AS target_account,
  s.kind,s.token,k.members,l,r,IFNULL(f.profiles,1000000000) AS name_refs,
  IFNULL(l.seed=r.seed AND l.seed>0,FALSE) AS same_id,
  s.kind='orcid' AS same_account,
  IFNULL(h.topic=g.topic,FALSE) AS common_topic,IFNULL(h.subfield=g.subfield,FALSE) AS common_subfield,
  IFNULL(ABS(h.year-g.year)<=5,FALSE) AS close_years
 FROM lm_key_members s JOIN lm_focus f0 ON f0.ref=s.ref JOIN lm_key_anchors k USING(kind,token)
 CROSS JOIN UNNEST(k.anchors) a CROSS JOIN UNNEST(s.witnesses) l CROSS JOIN UNNEST(a.witnesses) r
 JOIN `__WORKS__` h ON h.w=l.w AND h.ts=l.ts JOIN `__WORKS__` g ON g.w=r.w AND g.ts=r.ts
 LEFT JOIN `__OLD_NAMES__` f ON f.block=l.block
 WHERE s.ref!=a.ref AND l.w!=r.w AND l.paper!=r.paper
   AND (s.kind='orcid' OR (ARRAY_LENGTH(REGEXP_EXTRACT_ALL(l.block,r'[\p{L}]{2,}'))>=2
      AND NOT REGEXP_CONTAINS(l.block,r'\b(consortium|committee|collaboration|study group|investigators|task force|network|working group)\b')
      AND (IFNULL(f.profiles,1000000000)<=40 OR
           (IFNULL(f.profiles,1000000000)<=120 AND h.subfield=g.subfield AND ABS(h.year-g.year)<=5))))
), scored AS (
 SELECT *,
 12*CAST(same_account AS INT64)+4*CAST(same_id AS INT64)+2
 +CASE WHEN common_topic THEN 2 WHEN common_subfield THEN 1 ELSE 0 END
 +CAST(close_years AS INT64)+CAST(name_refs<=12 AS INT64) AS score
 FROM observed
 QUALIFY ROW_NUMBER() OVER(PARTITION BY source,target ORDER BY
   same_account DESC,same_id DESC,common_topic DESC,common_subfield DESC,close_years DESC,l.w DESC,r.w DESC,l.k,r.k)=1
)
SELECT source,target,STRUCT(target,target_n,target_state,CAST(NULL AS INT64) AS source_n,
 CAST(NULL AS STRING) AS source_state,CAST(NULL AS STRING) AS source_account,target_account,
 IF(same_account,'effective_orcid','same_openalex_id') AS result,score,same_id,same_account,
 FALSE AS team,FALSE AS aff,common_topic,common_subfield,close_years,
 STRUCT(kind,LEFT(token,500) AS signal,l,r,members) AS witness,members AS broadest_posting,name_refs) AS best,
 0 AS corroboration
FROM scored
QUALIFY ROW_NUMBER() OVER(PARTITION BY source ORDER BY score DESC,target_n DESC,target)<=5
