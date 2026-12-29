SELECT p.* FROM `__BASE__.provisional_names` p
WHERE NOT EXISTS (SELECT 1 FROM `__DEST__.affected_membership` a
 WHERE a.w=p.w AND a.ts=p.ts AND a.k=p.k AND a.profile_state='grouped')
