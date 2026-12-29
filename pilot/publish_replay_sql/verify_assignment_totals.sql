SELECT disposition,COUNT(*) AS positions,
 COUNTIF(profile_state='held') AS standalone_held,
 COUNTIF(profile_state='unresolved') AS standalone_unresolved,
 COUNTIF(profile_state='grouped_on_hold') AS grouped_on_hold
FROM `__DEST__.authorship_assignments`
GROUP BY disposition
ORDER BY disposition
