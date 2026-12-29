WITH yes AS (
 SELECT 'added' AS panel,a,b,best,source_n,target_n,strategy,explanation AS outcome
 FROM ar_y__R__
 QUALIFY ROW_NUMBER() OVER(PARTITION BY strategy ORDER BY FARM_FINGERPRINT(CONCAT(a,b)))<=33
), no_rank AS (
 SELECT 'retained' AS panel,e.a,e.b,e.best,e.source_n,e.target_n,e.strategy,
 CASE WHEN e.constraint_result!='eligible' THEN e.constraint_result WHEN x.classification IS NOT NULL THEN x.classification
  WHEN r.a IS NOT NULL THEN 'joint_profile_safeguard' ELSE 'competing_route_or_unavailable_root' END AS outcome
 FROM ar_e__R__ e LEFT JOIN ar_y__R__ y ON y.a=e.a AND y.b=e.b
 LEFT JOIN ar_r__R__ r ON r.a=e.a AND r.b=e.b
 LEFT JOIN ar_x__R__ x ON x.source=e.a
 WHERE y.a IS NULL
), declined AS (
 SELECT * FROM no_rank QUALIFY ROW_NUMBER() OVER(PARTITION BY outcome
 ORDER BY FARM_FINGERPRINT(CONCAT(a,b)))<=8
)
SELECT TO_JSON_STRING(t) AS payload FROM (SELECT * FROM yes UNION ALL SELECT * FROM declined) t LIMIT 200
