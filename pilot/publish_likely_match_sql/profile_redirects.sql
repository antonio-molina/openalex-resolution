SELECT b.previous_ref,COALESCE(r.profile_ref,b.profile_ref) AS profile_ref,b.evidence_json
FROM `__BASE__.profile_redirects` b LEFT JOIN `__DEST__.profile_route_delta` r ON b.profile_ref=r.previous_ref
UNION ALL
SELECT previous_ref,profile_ref,TO_JSON_STRING(STRUCT(rule,score,witness_profile)) AS evidence_json
FROM `__DEST__.profile_route_delta`
