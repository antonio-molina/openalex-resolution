SELECT COUNT(*) AS redirects,COUNT(DISTINCT r.previous_ref) AS unique_sources,
 COUNTIF(r.previous_ref=r.profile_ref OR r.profile_ref IS NULL OR t.previous_ref IS NOT NULL) AS invalid
FROM `__DEST__.profile_redirects` r LEFT JOIN `__DEST__.profile_route_delta` t ON t.previous_ref=r.profile_ref
