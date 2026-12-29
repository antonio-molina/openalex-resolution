SELECT p.* FROM `__BASE__.provisional_index` p
WHERE NOT EXISTS (SELECT 1 FROM `__DEST__.promotion_routes` r
 WHERE p.profile_ref=CONCAT('scitility-provisional:',TO_HEX(r.old_ref)))
