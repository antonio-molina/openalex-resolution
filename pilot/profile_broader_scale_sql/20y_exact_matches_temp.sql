CREATE TEMP TABLE os_exact_matches AS
WITH comparable AS (
 SELECT r.w,r.k,r.ts,r.source,r.target,hit AS evidence,n.paper,
 CASE WHEN q.block=n.block AND ARRAY_LENGTH(REGEXP_EXTRACT_ALL(q.block,r'[\p{L}]{2,}'))>=2 THEN TRUE
   WHEN likely_name_guard(TO_JSON_STRING(STRUCT([q.block] AS a,[n.block] AS b)))='compatible' THEN TRUE
   WHEN hit.account_hit AND (hit.aff_hit OR hit.team_hit)
      AND broader_name_typo(TO_JSON_STRING(STRUCT(q.block AS a,n.block AS b)))='near' THEN TRUE
   ELSE FALSE END AS compatible_names
 FROM os_routes r JOIN os_candidate_names q ON r.w=q.w AND r.k=q.k AND r.ts=q.ts AND r.source=q.ref
 CROSS JOIN UNNEST(r.witnesses) hit
 JOIN os_candidate_names n ON hit.w=n.w AND hit.k=n.k AND hit.ts=n.ts AND r.target=n.ref
 WHERE r.rule IN ('same_effective_orcid','openalex_id_with_context','cross_id_context') AND q.paper!=n.paper
   AND q.block IS NOT NULL AND n.block IS NOT NULL
)
SELECT w,k,ts,source,target,ARRAY_AGG(evidence ORDER BY evidence.account_hit DESC,evidence.seed_hit DESC,evidence.team_hit DESC,evidence.same_topic DESC,evidence.w DESC,evidence.k) AS witnesses,
 LOGICAL_OR(evidence.account_hit) AS account_hit,LOGICAL_OR(evidence.seed_hit) AS seed_hit,
 COUNT(DISTINCT IF(evidence.aff_hit OR evidence.team_hit,paper,NULL)) AS context_papers,
 COUNT(DISTINCT IF(evidence.aff_hit,paper,NULL)) AS aff_papers,
 LOGICAL_OR(evidence.team_hit) AS team_hit,LOGICAL_OR(evidence.nearby_aff) AS nearby_aff,
 LOGICAL_OR(evidence.aff_hit AND evidence.team_hit AND (evidence.nearby_aff OR evidence.same_topic)) AS corroborated_single
FROM comparable WHERE compatible_names GROUP BY w,k,ts,source,target
