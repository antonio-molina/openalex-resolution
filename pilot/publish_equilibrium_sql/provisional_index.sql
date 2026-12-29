SELECT p.* REPLACE(COALESCE(s.works,p.works) AS works,COALESCE(s.first_year,p.first_year) AS first_year,
 COALESCE(s.last_year,p.last_year) AS last_year,COALESCE(s.by_year_json,p.by_year_json) AS by_year_json,
 COALESCE(s.anchor,p.anchor) AS anchor)
FROM `__BASE__.provisional_index` p LEFT JOIN `__DEST__.affected_profile_stats` s USING(profile_ref)
WHERE NOT EXISTS(SELECT 1 FROM `__DEST__.profile_route_delta` r WHERE r.previous_ref=p.profile_ref)
