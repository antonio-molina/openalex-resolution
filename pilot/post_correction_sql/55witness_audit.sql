SELECT COUNT(*) AS route_witnesses,COUNTIF(
 l.w IS NULL OR r.w IS NULL OR l.profile_ref=r.profile_ref
 OR l.profile_ref NOT IN UNNEST(g.members) OR r.profile_ref NOT IN UNNEST(g.members)
 OR (p.previous_ref!=g.chosen.profile_ref AND NOT (p.previous_ref IN (l.profile_ref,r.profile_ref)
                                     AND g.chosen.profile_ref IN (l.profile_ref,r.profile_ref)))
 OR CASE p.rule
     WHEN 'same_effective_orcid' THEN l.account IS DISTINCT FROM JSON_VALUE(p.proof_json,'$.account')
                                   OR r.account IS DISTINCT FROM JSON_VALUE(p.proof_json,'$.account')
     WHEN 'same_seed_affiliation_or_coauthor' THEN l.seed IS DISTINCT FROM SAFE_CAST(JSON_VALUE(p.proof_json,'$.seed') AS INT64)
                                      OR r.seed IS DISTINCT FROM SAFE_CAST(JSON_VALUE(p.proof_json,'$.seed') AS INT64)
     ELSE TRUE END
) AS invalid
FROM corrected_routes p JOIN corrected_clusters g USING(survivor)
LEFT JOIN corrected_corpus l ON l.w=p.lw AND l.k=p.lk AND l.ts=p.left_version
LEFT JOIN corrected_corpus r ON r.w=p.rw AND r.k=p.rk AND r.ts=p.right_version
WHERE NOT g.ref_collision
