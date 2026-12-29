CREATE TEMP TABLE os_checked AS
WITH routing AS (
 SELECT e.*,x.ref AS new_source,x.block AS focal_block,y.ref AS new_target,p.account AS source_account,q.account AS target_account,
 q.n AS target_n,p.state AS source_state,q.state AS target_state,q.names AS target_names,q.name_count AS target_name_count,
 q.account_count AS target_account_count,q.works AS target_works,q.papers AS target_papers,
 s.a IS NOT NULL AS separated
 FROM ar_retrieval e JOIN os_core x ON x.w=e.w AND x.k=e.k AND x.ts=e.ts
 JOIN os_core y ON y.w=e.witnesses[OFFSET(0)].w AND y.k=e.witnesses[OFFSET(0)].k AND y.ts=e.witnesses[OFFSET(0)].ts
 JOIN os_profiles p ON p.ref=x.ref JOIN os_profiles q ON q.ref=y.ref
 LEFT JOIN os_separations s ON s.a=LEAST(x.ref,y.ref) AND s.b=GREATEST(x.ref,y.ref)
 WHERE x.state='provisional' AND y.state='grouped' AND x.ref!=y.ref
), matched AS (
 SELECT r.w,r.k,r.ts,r.new_source AS source,r.new_target AS target,r.rule,r.score,r.source_account,r.target_account,r.target_n,
  r.focal_block,FALSE AS broad_account,FALSE AS broad_context,r.account_hit AS same_account,
  ARRAY_AGG(wh ORDER BY wh.account_hit DESC,wh.seed_hit DESC,wh.team_hit DESC,wh.same_topic DESC,wh.w DESC,wh.k) AS witnesses,
  CASE WHEN r.separated THEN 'verified_separation'
   WHEN r.target_account_count>1 OR (r.source_account IS NOT NULL AND r.target_account IS NOT NULL
       AND r.source_account!=r.target_account) THEN 'conflicting_effective_orcids'
   WHEN r.target_n!=r.target_works OR r.target_n!=r.target_papers THEN 'repeated_paper_in_target_history'
   WHEN r.rule='same_effective_orcid' THEN 'eligible'
   WHEN r.target_name_count>16 THEN 'name_history_bound'
   WHEN r.target_name_count=1 AND r.focal_block=r.target_names[SAFE_OFFSET(0)] THEN 'eligible'
   WHEN likely_name_guard(TO_JSON_STRING(STRUCT([r.focal_block] AS a,r.target_names AS b)))='compatible' THEN 'eligible'
   ELSE 'incompatible_or_unconfirmed_history_names' END AS constraint_result
 FROM routing r CROSS JOIN UNNEST(r.witnesses) wh
 JOIN os_core h ON h.w=wh.w AND h.k=wh.k AND h.ts=wh.ts AND h.ref=r.new_target
 GROUP BY ALL
)
SELECT * REPLACE(CASE WHEN constraint_result!='eligible' THEN constraint_result
  WHEN rule='same_effective_orcid' AND EXISTS(SELECT 1 FROM UNNEST(witnesses) w WHERE w.account_hit) THEN 'eligible'
  WHEN rule='openalex_id_with_context' AND EXISTS(SELECT 1 FROM UNNEST(witnesses) w WHERE w.seed_hit AND (w.aff_hit OR w.team_hit)) THEN 'eligible'
  WHEN rule='cross_id_context' AND ((ARRAY_LENGTH(witnesses)>=2 AND
    (EXISTS(SELECT 1 FROM UNNEST(witnesses) w WHERE w.team_hit)
      OR ((SELECT COUNTIF(w.aff_hit) FROM UNNEST(witnesses) w)>=2 AND
           EXISTS(SELECT 1 FROM UNNEST(witnesses) w WHERE w.nearby_aff))))
    OR EXISTS(SELECT 1 FROM UNNEST(witnesses) w WHERE w.aff_hit AND w.team_hit AND (w.nearby_aff OR w.same_topic)))
    THEN 'eligible' ELSE 'insufficient_exact_byline_witnesses' END AS constraint_result)
FROM matched
QUALIFY ROW_NUMBER() OVER(PARTITION BY w,k,ts,source,target ORDER BY score DESC,rule)=1
