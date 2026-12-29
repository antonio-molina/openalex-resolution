SELECT COUNT(*) AS missing_link_steps FROM (
 SELECT r.source,r.target,step
 FROM lm_routes r CROSS JOIN UNNEST(r.path_refs) step
 LEFT JOIN lm_routes p ON p.source=step AND p.target=r.target
 WHERE p.source IS NULL
)
