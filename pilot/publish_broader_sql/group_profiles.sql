SELECT p.* REPLACE('grouped' AS profile_state,
 IF(p.replay_review_state IN ('held','hold_pending_indexed_doi_review'),'no_additional_hold',p.replay_review_state) AS replay_review_state,COALESCE(REGEXP_REPLACE(s.account,r'^(.{4})(.{4})(.{4})(.{4})$',r'\1-\2-\3-\4'),p.orcid) AS orcid,
 COALESCE(s.n,p.authorships) AS authorships,COALESCE(s.works,p.works) AS works,
 COALESCE(s.first_year,p.first_year) AS first_year,COALESCE(s.last_year,p.last_year) AS last_year,
 COALESCE(s.historical,p.historical_authorships) AS historical_authorships,
 COALESCE(s.in_2025,p.authorships_2025) AS authorships_2025,COALESCE(s.in_2026,p.authorships_2026) AS authorships_2026,
 COALESCE(s.by_year_json,p.by_year_json) AS by_year_json,COALESCE(s.aliases_json,p.aliases_json) AS aliases_json)
FROM `__BASE__.group_profiles` p LEFT JOIN `__DEST__.affected_profile_stats` s USING(profile_ref)
WHERE NOT EXISTS(SELECT 1 FROM `__DEST__.profile_route_delta` r WHERE r.previous_ref=p.profile_ref)
