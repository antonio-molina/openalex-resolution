SELECT COUNT(*) AS positions,
 COUNTIF(profile_state='grouped') AS grouped,COUNTIF(profile_state='grouped_on_hold') AS held,
 COUNTIF(profile_state='provisional') AS provisional,
 COUNTIF(reason_code IN ('same_effective_orcid','same_seed_affiliation_or_coauthor')) AS moved,
 COUNTIF(reason_code='release_after_effective_orcid_recheck') AS release_only,
 COUNTIF(profile_ref IS NULL OR NULLIF(TRIM(explanation),'') IS NULL OR
    STARTS_WITH(profile_ref,'scitility-provisional:') IS DISTINCT FROM (profile_state='provisional')) AS invalid
FROM `__DEST__.authorship_assignments`
