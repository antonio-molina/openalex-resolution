WITH expected AS (
 SELECT profile_ref AS ref,COUNT(*) AS n FROM `__EXPECTED__`
 WHERE profile_ref IN (SELECT profile_ref FROM `__DEST__.profile_route_delta`) GROUP BY profile_ref
)
SELECT COUNT(*) AS profiles,SUM(s.n) AS positions,COUNTIF(s.n IS DISTINCT FROM e.n) AS invalid
FROM `__DEST__.affected_profile_stats` s FULL OUTER JOIN expected e ON e.ref=s.profile_ref
