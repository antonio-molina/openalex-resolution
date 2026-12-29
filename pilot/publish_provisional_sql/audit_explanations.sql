SELECT COUNT(*) AS bylines,COUNTIF(profile_state='provisional') AS provisional,
       COUNTIF(profile_state IN ('grouped','grouped_on_hold')) AS established,
       COUNTIF(profile_state='grouped_on_hold') AS linked_holds,
       COUNTIF(profile_ref IS NULL OR reason_code IS NULL OR NULLIF(TRIM(explanation),'') IS NULL
          OR profile_state NOT IN ('grouped','grouped_on_hold','provisional')) AS invalid,
       COUNTIF(STARTS_WITH(profile_ref,'scitility-provisional:') IS DISTINCT FROM (profile_state='provisional')) AS mislabeled
FROM `__DEST__.authorship_assignments`
