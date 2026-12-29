SELECT a.previous_ref,COALESCE(r.target,a.profile_ref) AS profile_ref,a.evidence_json
FROM `__BASE__.profile_redirects` a LEFT JOIN `__DEST__.account_merge_routes` r ON r.source=a.profile_ref
UNION ALL
SELECT source,target,TO_JSON_STRING(STRUCT('compatible_indexed_orcid_complete_link_v1' AS rule,
 account AS effective_orcid,name_operation,lw,lk,lts,rw,rk,rts))
FROM `__DEST__.account_merge_routes`
