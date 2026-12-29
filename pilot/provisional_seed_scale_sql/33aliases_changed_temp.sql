CREATE TEMP TABLE scale_alias_updates AS
SELECT p.previous_ref,p.profile_ref AS previous_target,UPPER(TO_HEX(r.profile_ref)) AS profile_ref
FROM `__BASE__.profile_redirects` p JOIN scale_routes r
 ON p.profile_ref=CONCAT('scitility-provisional:',TO_HEX(r.old_ref))
