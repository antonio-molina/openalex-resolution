CREATE TEMP TABLE corrected_routes AS
WITH proof_refs AS (
 SELECT g.*,ref AS previous_ref,IF(ref=g.chosen.profile_ref,
   (SELECT x FROM UNNEST(g.members) x WHERE x!=ref ORDER BY x LIMIT 1),g.chosen.profile_ref) AS peer
 FROM corrected_clusters g CROSS JOIN UNNEST(g.members) ref
 WHERE NOT g.ref_collision AND (ref!=g.chosen.profile_ref OR g.promoted)
)
SELECT r.previous_ref,r.survivor,r.chosen.profile_ref AS survivor_before,r.chosen.canonical_name AS survivor_name,
 r.promoted,r.iteration,p.positions AS prior_bylines,p.canonical_name AS previous_name,p.established AS was_established,
 e.rule,e.proof_json,e.lw,e.lk,e.rw,e.rk,
 n1.ts AS left_version,n2.ts AS right_version
FROM proof_refs r JOIN corrected_profile_evidence p ON p.profile_ref=r.previous_ref
JOIN corrected_pair_decisions e ON e.ref_a=LEAST(r.previous_ref,r.peer) AND e.ref_b=GREATEST(r.previous_ref,r.peer)
 AND e.decision='compatible'
JOIN `__SCOPE__` n1 ON n1.w=e.lw JOIN `__SCOPE__` n2 ON n2.w=e.rw
