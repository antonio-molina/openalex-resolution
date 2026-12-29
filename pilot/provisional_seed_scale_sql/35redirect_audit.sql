WITH prior AS (
 SELECT COUNT(*) AS n FROM `__BASE__.profile_redirects`
), updates AS (
 SELECT COUNT(*) AS n,COUNT(DISTINCT previous_ref) AS unique_keys FROM scale_alias_updates
), retired AS (
 SELECT COUNT(*) AS n,COUNT(DISTINCT old_ref) AS unique_refs FROM scale_routes
)
SELECT prior.n AS prior_redirects,updates.n AS repointed,updates.unique_keys AS unique_repointed,
 retired.n AS new_redirects,retired.unique_refs AS unique_new_refs,
 (SELECT COUNT(*) FROM scale_routes r JOIN `__BASE__.profile_redirects` d
  ON d.previous_ref=CONCAT('scitility-provisional:',TO_HEX(r.old_ref))) AS retired_keys_already_aliased,
 (SELECT COUNT(*) FROM scale_profiles n JOIN `__BASE__.profile_redirects` d
  ON n.profile_ref=d.previous_ref) AS new_active_ids_previously_aliased,
 (SELECT COUNT(*) FROM scale_profiles n JOIN `__BASE__.group_profiles` p USING(profile_ref)) AS new_active_id_collisions,
 (SELECT COUNT(*) FROM scale_routes r LEFT JOIN scale_profiles g ON g.profile_ref=UPPER(TO_HEX(r.profile_ref))
  WHERE g.profile_ref IS NULL) AS missing_survivors
FROM prior,updates,retired
