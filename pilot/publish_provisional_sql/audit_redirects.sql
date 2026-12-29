WITH profiles AS (
 SELECT profile_ref FROM `__DEST__.provisional_index`
 UNION ALL SELECT profile_ref FROM `__DEST__.group_profiles`
)
SELECT COUNT(*) AS redirects,COUNT(*)-COUNT(DISTINCT r.previous_ref) AS duplicate_old_refs,
       COUNTIF(STARTS_WITH(r.previous_ref,'scitility-provisional:')) AS provisional_redirects,
       COUNTIF(p.profile_ref IS NULL OR r.previous_ref=r.profile_ref OR retired.previous_ref IS NOT NULL) AS invalid
FROM `__DEST__.profile_redirects` r
LEFT JOIN profiles p ON r.profile_ref=p.profile_ref
LEFT JOIN `__DEST__.profile_redirects` retired ON r.profile_ref=retired.previous_ref
