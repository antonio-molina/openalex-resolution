SELECT COUNT(*) AS profiles,COUNT(DISTINCT profile_ref) AS unique_profiles,
 SUM(authorships) AS positions,COUNTIF(profile_state='grouped') AS grouped_profiles,
 COUNTIF(profile_state='grouped_on_hold') AS held_profiles,COUNTIF(profile_state='provisional') AS provisional_profiles,
 SUM(IF(profile_state='provisional',authorships,0)) AS provisional_bylines,
 SUM(IF(profile_state='grouped_on_hold',authorships,0)) AS held_bylines,
 COUNTIF(profile_ref IS NULL OR NULLIF(TRIM(canonical_name),'') IS NULL OR works<1) AS invalid
FROM `__DEST__.author_profiles`
