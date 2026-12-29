CREATE TEMP TABLE lm_decisions AS
WITH covered AS (
 SELECT ref FROM lm_focus UNION DISTINCT SELECT source FROM lm_routes
), strongest AS (
 SELECT source,ARRAY_AGG(STRUCT(target,constraint_result AS result,score,witness)
  ORDER BY (constraint_result='eligible') DESC,score DESC,target LIMIT 1)[OFFSET(0)] AS best
 FROM lm_mapped GROUP BY source
)
SELECT s.ref,s.state,s.n,s.example,COALESCE(
 IF(p.source IS NULL,NULL,STRUCT(p.best.target AS target,'supported' AS result,p.best.score,p.best.witness)),
 c.best) AS best,
 CASE WHEN r.source IS NOT NULL THEN 'profile_addition'
  WHEN c.source IS NULL THEN 'prior_targets_resolved_to_source'
  WHEN c.best.result!='eligible' AND a.source IS NULL THEN c.best.result
  WHEN a.source IS NULL THEN 'separate_author_positions_on_same_work'
  WHEN NOT p.plausible_order THEN 'indistinguishable_candidates'
  WHEN pc.source IS NOT NULL THEN 'root_conflicts_with_profile'
  WHEN w.source IS NOT NULL THEN 'incoming_work_collision'
  WHEN o.source IS NOT NULL THEN 'conflicting_incoming_effective_orcids'
  WHEN g.source IS NOT NULL AND h.source IS NULL THEN 'incompatible_cluster_names_or_name_history_bound'
  WHEN m.source IS NOT NULL THEN 'verified_separation'
  WHEN h.source IS NOT NULL THEN 'direct_bridge_blocked'
  ELSE 'competing_route_has_no_safe_root'
 END AS outcome
FROM covered f JOIN lm_profiles s USING(ref)
LEFT JOIN strongest c ON c.source=s.ref
LEFT JOIN lm_available a ON a.source=s.ref
LEFT JOIN lm_preferred p ON p.source=s.ref
LEFT JOIN lm_path_conflicts pc ON pc.source=s.ref
LEFT JOIN lm_work_losers w ON w.source=s.ref
LEFT JOIN lm_account_losers o ON o.source=s.ref
LEFT JOIN lm_safe g ON g.source=s.ref
LEFT JOIN lm_safe_names h ON h.source=s.ref
LEFT JOIN lm_manual_losers m ON m.source=s.ref
LEFT JOIN lm_routes r ON r.source=s.ref
