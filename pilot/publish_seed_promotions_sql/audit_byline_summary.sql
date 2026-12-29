SELECT w.slice_end,a.profile_state,COUNT(*) AS bylines,
       COUNTIF(a.reason_code='same_openalex_id_name_affiliation_or_distinctive_coauthor') AS promoted,
       COUNTIF(w.work_id IS NULL OR a.profile_ref IS NULL OR a.reason_code IS NULL
          OR NULLIF(TRIM(a.explanation),'') IS NULL
          OR STARTS_WITH(a.profile_ref,'scitility-provisional:') IS DISTINCT FROM (a.profile_state='provisional')) AS invalid
FROM `__DEST__.authorship_assignments` a
LEFT JOIN `__DEST__.work_versions` w USING(work_id,source_updated_at)
GROUP BY w.slice_end,a.profile_state ORDER BY w.slice_end DESC,a.profile_state
