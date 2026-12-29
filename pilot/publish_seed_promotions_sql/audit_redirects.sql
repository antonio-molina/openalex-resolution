WITH counts AS (
 SELECT COUNT(*) AS n,COUNT(DISTINCT previous_ref) AS unique_keys FROM `__DEST__.profile_redirects`
), direct AS (
 SELECT COUNT(*) AS n FROM `__DEST__.promotion_routes` r
 JOIN `__DEST__.promoted_profiles` p ON p.profile_ref=UPPER(TO_HEX(r.profile_ref))
), retained_aliases AS (
 SELECT COUNT(*) AS n FROM `__DEST__.redirect_target_updates` d
 JOIN `__BASE__.profile_redirects` old ON old.previous_ref=d.previous_ref AND old.profile_ref=d.previous_target
 JOIN `__DEST__.promoted_profiles` p ON p.profile_ref=d.profile_ref
)
SELECT counts.n AS redirects,counts.unique_keys AS unique_redirects,direct.n AS direct_new_redirects,
       retained_aliases.n AS repointed_existing_aliases
FROM counts,direct,retained_aliases
