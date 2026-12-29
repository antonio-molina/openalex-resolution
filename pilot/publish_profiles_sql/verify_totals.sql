SELECT COUNT(*) AS profiles,SUM(authorships) AS authorships,
 COUNTIF(standalone_work_id IS NOT NULL) AS standalone,
 COUNTIF(standalone_work_id IS NOT NULL AND profile_state='held') AS standalone_held,
 COUNTIF(standalone_work_id IS NOT NULL AND profile_state='unresolved') AS standalone_unresolved,
 COUNTIF(standalone_work_id IS NULL AND profile_state='grouped_on_hold') AS shared_held
FROM `singular-ally-404614.openalex_resolution_sept26_profiles_2014_2026_v1.author_profiles`
