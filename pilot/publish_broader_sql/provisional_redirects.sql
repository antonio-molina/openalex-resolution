SELECT b.previous_ref,COALESCE(r.profile_ref,b.profile_ref) AS profile_ref,b.reason_code
FROM `__BASE__.provisional_redirects` b LEFT JOIN `__DEST__.profile_route_delta` r ON b.profile_ref=r.previous_ref
UNION ALL
SELECT previous_ref,profile_ref,'broader_round10_redirect' AS reason_code
FROM `__DEST__.profile_route_delta` WHERE STARTS_WITH(previous_ref,'scitility-provisional:')
