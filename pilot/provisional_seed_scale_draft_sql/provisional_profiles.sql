SELECT p.* FROM `__BASE__.provisional_profiles` p
WHERE NOT EXISTS (SELECT 1 FROM `__ROUTES__` r
                  WHERE p.profile_ref=CONCAT('scitility-provisional:',TO_HEX(r.old_ref)))
