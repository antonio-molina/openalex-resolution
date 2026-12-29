SELECT p.* REPLACE(
 IF(h.profile_ref IS NULL,p.profile_state,'grouped') AS profile_state,
 IF(h.profile_ref IS NULL,p.replay_review_state,'no_additional_hold') AS replay_review_state)
FROM `__BASE__.group_profiles` p LEFT JOIN `__DEST__.orcid_hold_releases` h USING(profile_ref)
