SELECT a.previous_ref,COALESCE(r.target,a.profile_ref) AS profile_ref,a.reason_code
FROM `__BASE__.provisional_redirects` a LEFT JOIN `__DEST__.account_merge_routes` r ON r.source=a.profile_ref
UNION ALL
SELECT source,target,'compatible_indexed_orcid_complete_link_v1' FROM `__DEST__.account_merge_routes`
