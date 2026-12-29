WITH verdicts AS (
 SELECT e.a,e.b,e.constraint_result,
  CASE WHEN p.block=q.block AND ARRAY_LENGTH(REGEXP_EXTRACT_ALL(p.block,r'[\p{L}]{2,}'))>=2
    THEN 'compatible'
    ELSE likely_name_guard(TO_JSON_STRING(STRUCT([p.block] AS a,[q.block] AS b))) END AS exact_name,
  CASE WHEN e.constraint_result='name_history_bound' THEN 'history_bound'
    ELSE likely_name_guard(TO_JSON_STRING(STRUCT(s.names AS a,t.names AS b))) END AS history_name
 FROM ar_e__R__ e
 JOIN ar_base p ON p.w=e.best.aw AND p.k=e.best.ak AND p.ts=e.best.ats
 JOIN ar_base q ON q.w=e.best.bw AND q.k=e.best.bk AND q.ts=e.best.bts
 JOIN ar_p__P__ s ON s.ref=e.a JOIN ar_p__P__ t ON t.ref=e.b
 WHERE e.best.strength=100 AND p.account IS NOT NULL AND p.account=q.account
 AND e.constraint_result IN ('incompatible_or_unconfirmed_names','name_history_bound')
)
SELECT history_name,exact_name,COUNT(*) AS candidate_edges,COUNT(DISTINCT a) AS distinct_sources
FROM verdicts GROUP BY 1,2 ORDER BY candidate_edges DESC
