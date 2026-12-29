SELECT p.* FROM `__BASE__.group_profiles` p
WHERE NOT EXISTS (SELECT 1 FROM `__DEST__.merge_membership` m WHERE m.member=p.profile_ref)
UNION ALL
SELECT * FROM `__DEST__.merged_profiles`
