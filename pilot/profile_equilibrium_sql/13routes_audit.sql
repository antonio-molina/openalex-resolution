SELECT COUNT(*) AS routes,COUNT(DISTINCT r.previous_ref) AS unique_sources,
 COUNTIF(r.previous_ref=target OR target IS NULL OR NULLIF(TRIM(explanation),'') IS NULL
  OR NOT STARTS_WITH(r.previous_ref,'scitility-provisional:')) AS invalid,
 COUNTIF(r2.previous_ref IS NOT NULL) AS intermediate_targets
FROM eq_routes r LEFT JOIN (SELECT DISTINCT previous_ref FROM eq_routes) r2 ON r.target=r2.previous_ref
