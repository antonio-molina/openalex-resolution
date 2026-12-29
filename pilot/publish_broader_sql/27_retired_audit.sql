SELECT COUNT(*) AS retired_refs,COUNT(DISTINCT a.previous_ref) AS unique_sources,
 COUNTIF(b.profile_ref IS NULL OR a.previous_ref=a.profile_ref OR c.previous_ref IS NOT NULL) AS invalid
FROM bp_route_delta a LEFT JOIN (SELECT DISTINCT profile_ref FROM `__FINAL10__`) b USING(profile_ref)
LEFT JOIN bp_route_delta c ON c.previous_ref=a.profile_ref
