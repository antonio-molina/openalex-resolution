SELECT COUNT(*) AS profiles,COUNTIF(p.profile_state='grouped_on_hold') AS held_profiles,
 COUNTIF(r.profile_ref IS NOT NULL AND p.profile_state='grouped') AS released_profiles,
 SUM(IF(r.profile_ref IS NOT NULL,p.authorships,0)) AS released_bylines
FROM `__DEST__.author_profiles` p LEFT JOIN `__DEST__.orcid_hold_releases` r USING(profile_ref)
