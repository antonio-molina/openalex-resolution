SELECT p.previous_ref,COALESCE(r.new_ref,p.profile_ref) AS profile_ref,p.evidence_json
FROM `__BASE__.profile_redirects` p
LEFT JOIN `__DEST__.merge_redirects` r ON p.profile_ref=r.old_ref
UNION ALL
SELECT old_ref,new_ref,evidence_json FROM `__DEST__.merge_redirects`
