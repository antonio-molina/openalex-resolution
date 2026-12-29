SELECT COUNTIF(standalone_work_id IS NULL) AS shared_profiles,SUM(authorships) AS positions,
       SUM(IF(standalone_work_id IS NULL,authorships,0)) AS grouped,
       COUNTIF(standalone_work_id IS NOT NULL AND profile_state='held') AS held_standalone,
       COUNTIF(standalone_work_id IS NOT NULL AND profile_state='unresolved') AS unresolved
FROM `__DEST__.author_profiles`
