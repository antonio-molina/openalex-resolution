SELECT c.* REPLACE(
 COALESCE(r.survivor,c.profile_ref) AS profile_ref,
 IF(r.previous_ref IS NULL,c.profile_state,'grouped') AS profile_state,
 COALESCE(o.survivor,c.owner_profile_ref) AS owner_profile_ref)
FROM `__BASE__.orcid_corrections` c
LEFT JOIN `__DEST__.profile_merge_routes` r ON r.previous_ref=c.profile_ref
LEFT JOIN `__DEST__.profile_merge_routes` o ON o.previous_ref=c.owner_profile_ref
