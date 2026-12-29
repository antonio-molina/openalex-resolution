SELECT p.* REPLACE(
 IF(h.profile_ref IS NULL,p.profile_state,'grouped') AS profile_state,
 IF(h.profile_ref IS NULL,p.replay_review_state,'no_additional_hold') AS replay_review_state)
FROM `__BASE__.group_profiles` p
LEFT JOIN `__DEST__.profile_merge_routes` r ON r.previous_ref=p.profile_ref
LEFT JOIN `__DEST__.profile_merge_totals` t ON t.profile_ref=p.profile_ref
LEFT JOIN `__DEST__.hold_release_overlay` h ON h.profile_ref=p.profile_ref
WHERE r.previous_ref IS NULL AND t.profile_ref IS NULL
UNION ALL SELECT * FROM `__DEST__.merged_profiles`
