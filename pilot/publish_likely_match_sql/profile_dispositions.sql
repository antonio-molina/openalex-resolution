SELECT profile_ref,previous_authorships,remaining_authorships,moved_out,disposition
FROM `__BASE__.profile_dispositions` b
WHERE NOT EXISTS(SELECT 1 FROM `__DEST__.profile_route_delta` r WHERE r.previous_ref=b.profile_ref)
UNION ALL
SELECT p.profile_ref,p.authorships AS previous_authorships,0 AS remaining_authorships,
 p.authorships AS moved_out,'retired_with_profile_redirect' AS disposition
FROM `__BASE__.provisional_profiles` p JOIN `__DEST__.profile_route_delta` r ON p.profile_ref=r.previous_ref
