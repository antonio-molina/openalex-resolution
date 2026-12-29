SELECT p.* REPLACE(
 COALESCE(s.n,p.works) AS works,
 COALESCE(s.first_year,p.first_year) AS first_year,COALESCE(s.last_year,p.last_year) AS last_year,
 COALESCE(s.by_year_json,p.by_year_json) AS by_year_json)
FROM `__BASE__.provisional_index` p LEFT JOIN `__DEST__.merged_profile_stats` s USING(profile_ref)
LEFT JOIN `__DEST__.account_merge_routes` r ON r.source=p.profile_ref
WHERE r.source IS NULL
