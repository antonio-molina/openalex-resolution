WITH actual_updates AS (
 SELECT p.previous_ref,p.profile_ref AS previous_target,r.new_ref
 FROM `__BASE__.profile_redirects` p JOIN `__DEST__.merge_redirects` r ON p.profile_ref=r.old_ref
)
SELECT (SELECT COUNT(*) FROM `__DEST__.profile_redirects`) AS redirects,
       (SELECT COUNT(DISTINCT previous_ref) FROM `__DEST__.profile_redirects`) AS unique_redirects,
       (SELECT COUNT(*) FROM actual_updates) AS repointed,
       (SELECT COUNT(*) FROM actual_updates a FULL JOIN `__DEST__.redirect_target_updates` e USING(previous_ref)
        WHERE a.previous_target IS DISTINCT FROM e.previous_target OR a.new_ref IS DISTINCT FROM e.new_ref) AS update_errors,
       (SELECT COUNT(*) FROM `__DEST__.merge_redirects` r LEFT JOIN `__DEST__.group_profiles` p ON r.new_ref=p.profile_ref
        WHERE p.profile_ref IS NULL) AS missing_survivors,
       (SELECT COUNT(*) FROM `__DEST__.merge_redirects` r JOIN `__DEST__.profile_redirects` p ON r.new_ref=p.previous_ref) AS chained_targets
