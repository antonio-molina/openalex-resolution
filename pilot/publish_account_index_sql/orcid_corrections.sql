SELECT c.* REPLACE(COALESCE(r.target,c.profile_ref) AS profile_ref,
 COALESCE(r.target_state,c.profile_state) AS profile_state,
 COALESCE(o.target,c.owner_profile_ref) AS owner_profile_ref)
FROM `__BASE__.orcid_corrections` c LEFT JOIN `__DEST__.account_merge_routes` r ON r.source=c.profile_ref
LEFT JOIN `__DEST__.account_merge_routes` o ON o.source=c.owner_profile_ref
