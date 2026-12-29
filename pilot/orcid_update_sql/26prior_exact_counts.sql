SELECT y,COUNT(*) AS positions,COUNT(DISTINCT TO_JSON_STRING(STRUCT(w,k))) AS unique_positions,
 COUNT(DISTINCT profile) AS profiles
FROM prior_exact_recheck GROUP BY y ORDER BY y DESC
