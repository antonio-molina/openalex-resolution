SELECT p.* REPLACE(
 IF(r.profile_ref IS NULL,p.profile_state,'grouped') AS profile_state,
 IF(r.profile_ref IS NULL,p.replay_review_state,'no_additional_hold') AS replay_review_state)
FROM `__BASE__.group_profiles` p LEFT JOIN `__RELEASES__` r USING(profile_ref)
