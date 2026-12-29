SELECT p.previous_ref,COALESCE(r.survivor,p.profile_ref) AS profile_ref,p.evidence_json
FROM `__BASE__.profile_redirects` p LEFT JOIN __ROUTES__ r ON r.previous_ref=p.profile_ref
UNION ALL
SELECT previous_ref,survivor,TO_JSON_STRING(STRUCT(rule,PARSE_JSON(proof_json) AS direct_comparison,
 left_version,right_version)) AS evidence_json FROM __ROUTES__
