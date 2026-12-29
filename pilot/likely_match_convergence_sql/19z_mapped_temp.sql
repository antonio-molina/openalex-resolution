CREATE TEMP TABLE lm_mapped AS
WITH combined AS (
 SELECT *,TRUE AS archived FROM lm_archived_edges
 UNION ALL SELECT *,FALSE AS archived FROM lm_native_edges
), evaluated AS (
 SELECT c.source,c.target,c.best,c.corroboration,c.archived,a.n AS source_n,a.state AS source_state,
   a.account AS source_account,b.n AS target_n,b.state AS target_state,b.account AS target_account,
   CASE WHEN NOT a.unique_works OR NOT b.unique_works THEN 'separate_author_positions_on_same_work'
    WHEN a.account_count>1 OR b.account_count>1 OR (a.account IS NOT NULL AND b.account IS NOT NULL AND a.account!=b.account)
         THEN 'conflicting_effective_orcids'
    WHEN a.name_count>16 OR b.name_count>16 THEN 'name_history_bound'
    WHEN m.a IS NOT NULL THEN 'verified_separation'
    WHEN a.name_count=1 AND b.name_count=1 AND a.names[SAFE_OFFSET(0)]=b.names[SAFE_OFFSET(0)]
         AND (c.archived OR ARRAY_LENGTH(REGEXP_EXTRACT_ALL(a.names[SAFE_OFFSET(0)],r'[\p{L}]{2,}'))>=2) THEN 'eligible'
    ELSE likely_name_guard(TO_JSON_STRING(STRUCT(a.names AS a,b.names AS b))) END AS name_result
 FROM combined c JOIN lm_profiles a ON a.ref=c.source JOIN lm_profiles b ON b.ref=c.target
 LEFT JOIN lm_manual m ON m.a=LEAST(c.source,c.target) AND m.b=GREATEST(c.source,c.target)
), ranked AS (
 SELECT *,
  CASE WHEN name_result IN ('eligible','compatible') OR (archived AND name_result='unknown') THEN 'eligible'
       WHEN name_result='conflict' THEN 'incompatible_full_names'
       WHEN name_result='unknown' THEN 'insufficient_name_alignment'
       ELSE name_result END AS constraint_result
 FROM evaluated
)
SELECT source,best.* REPLACE(target AS target,target_n AS target_n,target_state AS target_state,
 source_n AS source_n,source_state AS source_state,source_account AS source_account,
 target_account AS target_account,(best.score+corroboration) AS score),constraint_result
FROM ranked
QUALIFY ROW_NUMBER() OVER(PARTITION BY source,target ORDER BY
 (constraint_result='eligible') DESC,best.score+corroboration DESC,archived DESC,best.witness.l.w,best.witness.r.w)=1
