SELECT COUNT(*) AS authorships,COUNTIF(profile_state IN ('grouped','grouped_on_hold')) AS grouped,
       COUNTIF(profile_state='unresolved') AS unresolved,COUNTIF(profile_state='held') AS held,
       COUNTIF(profile_state='grouped_on_hold') AS grouped_on_hold,
       COUNTIF(reason_code IN ('existing_exact_orcid_name','existing_orcid_compatible_name',
                              'new_orcid_exact_name','new_orcid_compatible_name')) AS changes,
       COUNTIF(profile_ref IS NULL OR reason_code IS NULL OR explanation IS NULL OR TRIM(explanation)='') AS incomplete,
       COUNTIF(STARTS_WITH(reason_code,'hold_') AND profile_state NOT IN ('held','grouped_on_hold')) AS released_holds
FROM `__DEST__.authorship_assignments`
