SELECT y,
 COUNT(DISTINCT w) AS works,COUNT(*) AS positions,
 COUNTIF(profile IS NOT NULL) AS grouped,
 COUNTIF(profile IS NULL AND code NOT IN ('U','N','S')) AS packed_held,
 COUNTIF(code IN ('U','N','S')) AS packed_unresolved
FROM rule_positions GROUP BY y ORDER BY y DESC
