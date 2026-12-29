SELECT COUNT(*) AS positions,COUNTIF(a.profile_state IN ('held','grouped_on_hold')) AS held,
       COUNTIF(a.profile_state='unresolved') AS unresolved,
       COUNTIF(a.profile_state IN ('grouped','grouped_on_hold')) AS grouped,
       COUNTIF(a.profile_ref IS NULL OR a.reason_code IS NULL OR a.explanation IS NULL OR TRIM(a.explanation)='') AS missing,
       COUNTIF(r.previous_ref IS NOT NULL) AS bad_retired_refs,
       COUNTIF(a.reason_code='attach_after_profile_merge') AS appended,
       COUNTIF(a.reason_code='profile_fragment_merged') AS relocated
FROM `__DEST__.authorship_assignments` a
LEFT JOIN `__DEST__.profile_redirects` r ON r.previous_ref=a.profile_ref
