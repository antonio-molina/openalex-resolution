SELECT p.previous_ref,COALESCE(u.profile_ref,p.profile_ref) AS profile_ref,p.reason_code
FROM `__BASE__.provisional_redirects` p LEFT JOIN `__DEST__.redirect_target_updates` u USING(previous_ref)
UNION ALL
SELECT CONCAT('scitility-provisional:',TO_HEX(r.old_ref)),UPPER(TO_HEX(r.profile_ref)),
 'same_openalex_id_name_affiliation_or_distinctive_coauthor'
FROM `__DEST__.promotion_routes` r
