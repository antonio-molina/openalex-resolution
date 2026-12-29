CREATE TEMP TABLE os_routes AS
WITH edges AS (
 __CANDIDATES_UNION__ UNION ALL SELECT * FROM os_account_edges
), grouped AS (
 SELECT w,k,ts,source,target,LOGICAL_OR(same_account) AS same_account,
 LOGICAL_OR(seed_context) AS seed_context,LOGICAL_OR(aff_context) AS aff_context,LOGICAL_OR(same_topic) AS same_topic,
 ARRAY_CONCAT_AGG(aff_papers) AS af,ARRAY_CONCAT_AGG(team_papers) AS tm,
 ARRAY_CONCAT_AGG(context_papers) AS cp,ARRAY_CONCAT_AGG(evidence LIMIT 16) AS ev,
 LOGICAL_OR(broad_account) AS broad_account,LOGICAL_OR(broad_context) AS broad_context
 FROM edges GROUP BY w,k,ts,source,target
), rated AS (
 SELECT * EXCEPT(af,tm,cp,ev),
 (SELECT COUNT(DISTINCT x) FROM UNNEST(af) x) AS aff_n,
 (SELECT COUNT(DISTINCT x) FROM UNNEST(tm) x) AS team_n,
 (SELECT COUNT(DISTINCT x) FROM UNNEST(cp) x) AS context_n,
 ARRAY(SELECT AS STRUCT w,k,ts,LOGICAL_OR(account_hit) AS account_hit,LOGICAL_OR(seed_hit) AS seed_hit,
     LOGICAL_OR(aff_hit) AS aff_hit,LOGICAL_OR(team_hit) AS team_hit,LOGICAL_OR(nearby_aff) AS nearby_aff,
     LOGICAL_OR(same_topic) AS same_topic
    FROM UNNEST(ev) GROUP BY w,k,ts ORDER BY account_hit DESC,seed_hit DESC,team_hit DESC,same_topic DESC,w DESC,k LIMIT 4) AS witnesses
 FROM grouped
)
SELECT *, CASE WHEN target IS NULL THEN 'bounded_posting'
 WHEN same_account THEN 'same_effective_orcid'
 WHEN seed_context THEN 'openalex_id_with_context'
 WHEN (context_n>=2 AND (team_n>=1 OR (aff_n>=2 AND aff_context)))
  OR EXISTS(SELECT 1 FROM UNNEST(witnesses) w WHERE w.aff_hit AND w.team_hit AND (w.nearby_aff OR w.same_topic)) THEN 'cross_id_context'
 ELSE 'insufficient_context' END AS rule,
 CASE WHEN same_account THEN 100 ELSE 20 END+3*LEAST(2,team_n)+2*LEAST(2,aff_n)+LEAST(2,context_n)
  +CAST(same_topic AS INT64)+CAST(aff_context AS INT64) AS score
FROM rated
