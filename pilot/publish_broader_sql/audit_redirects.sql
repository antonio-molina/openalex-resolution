WITH active AS (SELECT DISTINCT profile_ref FROM `__EXPECTED__`),
baseline AS (
 SELECT COUNTIF(f.profile_ref IS NULL) AS missing_before
 FROM `__BASE__.profile_redirects` r LEFT JOIN `__DEST__.profile_route_delta` d ON r.profile_ref=d.previous_ref
 LEFT JOIN active f ON f.profile_ref=COALESCE(d.profile_ref,r.profile_ref)
), actual AS (
 SELECT COUNT(*) AS redirects,COUNT(DISTINCT r.previous_ref) AS unique_sources,
 COUNTIF(f.profile_ref IS NULL) AS missing_after,
 COUNTIF(s.profile_ref IS NOT NULL) AS live_sources
 FROM `__DEST__.profile_redirects` r LEFT JOIN active f ON f.profile_ref=r.profile_ref
 LEFT JOIN active s ON s.profile_ref=r.previous_ref
)
SELECT * FROM actual CROSS JOIN baseline
