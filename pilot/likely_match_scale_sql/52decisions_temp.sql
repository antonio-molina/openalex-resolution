CREATE TEMP TABLE lm_decisions AS
WITH candidate AS (
 SELECT source,ARRAY_AGG(STRUCT(target,result,score,witness) ORDER BY
   (result IN ('effective_orcid','same_openalex_id','cross_openalex_id')) DESC,score DESC,target LIMIT 1)[OFFSET(0)] AS best
 FROM lm_ranked GROUP BY source
)
SELECT s.ref,s.state,s.n,s.example,c.best,
 CASE WHEN r.source IS NOT NULL THEN 'profile_addition'
  WHEN b.source IS NULL AND c.source IS NULL THEN 'no_candidate'
  WHEN b.source IS NULL THEN c.best.result
  WHEN a.source IS NULL THEN 'separate_author_positions_on_same_work'
  WHEN p.source IS NOT NULL AND NOT p.plausible_order THEN 'indistinguishable_candidates'
  WHEN w.source IS NOT NULL THEN 'incoming_work_collision'
  WHEN o.source IS NOT NULL THEN 'conflicting_incoming_effective_orcids'
  WHEN g.source IS NOT NULL AND h.source IS NULL THEN 'incompatible_cluster_names_or_name_history_bound'
  WHEN m.source IS NOT NULL THEN 'verified_separation'
  ELSE 'competing_route_or_unavailable_root'
 END AS outcome
FROM lm_profiles s LEFT JOIN candidate c ON c.source=s.ref
LEFT JOIN lm_best b ON b.source=s.ref
LEFT JOIN lm_available a ON a.source=s.ref
LEFT JOIN lm_preferred p ON p.source=s.ref
LEFT JOIN lm_work_losers w ON w.source=s.ref
LEFT JOIN lm_account_losers o ON o.source=s.ref
LEFT JOIN lm_safe g ON g.source=s.ref
LEFT JOIN lm_safe_names h ON h.source=s.ref
LEFT JOIN lm_manual_losers m ON m.source=s.ref
LEFT JOIN lm_routes r ON r.source=s.ref
