SELECT COUNT(*) AS positions,COUNTIF(profile_state='grouped') AS grouped,
 COUNTIF(profile_state='provisional') AS provisional,COUNTIF(profile_state='grouped_on_hold') AS held,
 COUNTIF(reason_code='compatible_indexed_orcid_complete_link_v1') AS moved,
 COUNTIF(profile_ref IS NULL OR NULLIF(TRIM(explanation),'') IS NULL OR
 STARTS_WITH(profile_ref,'scitility-provisional:') IS DISTINCT FROM (profile_state='provisional')) AS invalid
FROM `__DEST__.authorship_assignments`
