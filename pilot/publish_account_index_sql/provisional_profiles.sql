SELECT p.* REPLACE(
 COALESCE(s.n,p.works) AS works,COALESCE(s.n,p.authorships) AS authorships,
 COALESCE(s.first_year,p.first_year) AS first_year,COALESCE(s.last_year,p.last_year) AS last_year,
 COALESCE(s.by_year_json,p.by_year_json) AS by_year_json,COALESCE(s.aliases_json,p.aliases_json) AS aliases_json,
 IF(s.profile_ref IS NULL,p.standalone_work_id,NULL) AS standalone_work_id,
 IF(s.profile_ref IS NULL,p.standalone_source_updated_at,NULL) AS standalone_source_updated_at,
 IF(s.profile_ref IS NULL,p.standalone_author_offset,NULL) AS standalone_author_offset,
 IF(s.profile_ref IS NULL,p.standalone_disposition,NULL) AS standalone_disposition)
FROM `__BASE__.provisional_profiles` p LEFT JOIN `__DEST__.merged_profile_stats` s USING(profile_ref)
LEFT JOIN `__DEST__.account_merge_routes` r ON r.source=p.profile_ref
WHERE r.source IS NULL
