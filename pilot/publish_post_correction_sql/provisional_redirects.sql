SELECT p.* REPLACE(COALESCE(r.survivor,p.profile_ref) AS profile_ref)
FROM `__BASE__.provisional_redirects` p LEFT JOIN `__DEST__.profile_merge_routes` r ON r.previous_ref=p.profile_ref
UNION ALL
SELECT previous_ref,survivor,rule FROM `__DEST__.profile_merge_routes` WHERE NOT was_established
