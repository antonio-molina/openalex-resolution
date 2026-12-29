SELECT COUNT(*) AS previous_redirects,COUNTIF(s.previous_ref IS NOT NULL) AS repointed_existing_targets,
 COUNTIF(b.previous_ref IS NOT NULL) AS new_key_conflicts,
 COUNTIF(p.previous_ref=COALESCE(s.survivor,p.profile_ref)) AS circular_redirects
FROM `__BASE__.profile_redirects` p
LEFT JOIN corrected_routes s ON s.previous_ref=p.profile_ref
LEFT JOIN corrected_routes b ON b.previous_ref=p.previous_ref
