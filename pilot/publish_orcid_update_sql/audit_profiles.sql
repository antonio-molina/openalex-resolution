SELECT COUNT(*) AS profiles,SUM(authorships) AS authorships,
       COUNTIF(standalone_work_id IS NULL) AS shared_profiles,
       SUM(IF(standalone_work_id IS NULL,authorships,0)) AS grouped_authorships,
       COUNTIF(standalone_work_id IS NULL AND profile_state='grouped_on_hold') AS groups_on_hold,
       COUNTIF(standalone_work_id IS NOT NULL AND profile_state='held') AS held_standalone,
       COUNTIF(standalone_work_id IS NOT NULL AND profile_state='unresolved') AS unresolved_standalone
FROM `__DEST__.author_profiles`
