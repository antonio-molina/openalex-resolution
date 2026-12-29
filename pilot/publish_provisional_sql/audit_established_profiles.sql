SELECT COUNT(*) AS profiles,COUNT(DISTINCT profile_ref) AS unique_profiles,SUM(authorships) AS linked_positions,
       COUNTIF(STARTS_WITH(profile_ref,'scitility-provisional:')) AS mislabeled
FROM `__DEST__.group_profiles`
