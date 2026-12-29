SELECT p.* REPLACE(COALESCE(REGEXP_REPLACE(s.account,r'^(.{4})(.{4})(.{4})(.{4})$',r'\1-\2-\3-\4'),p.orcid) AS orcid,
 COALESCE(s.n,p.authorships) AS authorships,COALESCE(s.works,p.works) AS works,
 COALESCE(s.first_year,p.first_year) AS first_year,COALESCE(s.last_year,p.last_year) AS last_year,
 COALESCE(s.by_year_json,p.by_year_json) AS by_year_json,COALESCE(s.aliases_json,p.aliases_json) AS aliases_json,
 CASE WHEN s.profile_ref IS NULL THEN p.standalone_work_id WHEN s.n=1 THEN CONCAT('https://openalex.org/W',s.anchor.w) END AS standalone_work_id,
 CASE WHEN s.profile_ref IS NULL THEN p.standalone_source_updated_at WHEN s.n=1 THEN s.anchor.ts END AS standalone_source_updated_at,
 CASE WHEN s.profile_ref IS NULL THEN p.standalone_author_offset WHEN s.n=1 THEN s.anchor.k END AS standalone_author_offset,
 CASE WHEN s.profile_ref IS NULL THEN p.standalone_disposition WHEN s.n=1 THEN 'provisional' END AS standalone_disposition)
FROM `__BASE__.provisional_profiles` p LEFT JOIN `__DEST__.affected_profile_stats` s USING(profile_ref)
WHERE NOT EXISTS(SELECT 1 FROM `__DEST__.profile_route_delta` r WHERE r.previous_ref=p.profile_ref)
