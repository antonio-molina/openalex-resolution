WITH expected AS (
 SELECT ref,COUNT(*) AS n FROM `__EXPECTED__`
 WHERE ref IN (SELECT profile_ref FROM `__DEST__.profile_route_delta`) GROUP BY ref
)
SELECT COUNT(*) AS profiles,SUM(s.n) AS positions,COUNTIF(s.n IS DISTINCT FROM e.n) AS invalid
FROM `__DEST__.affected_profile_stats` s FULL OUTER JOIN expected e ON e.ref=s.profile_ref
