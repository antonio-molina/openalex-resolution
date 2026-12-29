SELECT COUNT(*) AS profiles,COUNTIF(profile_state='grouped_on_hold') AS held,
 COUNTIF(profile_state='grouped') AS grouped,COUNTIF(profile_state='provisional') AS provisional,
 SUM(authorships) AS bylines,COUNTIF(profile_ref IS NULL OR NULLIF(TRIM(canonical_name),'') IS NULL) AS invalid
FROM `__DEST__.author_profiles`
