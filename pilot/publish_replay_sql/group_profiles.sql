SELECT p.*,
 CASE WHEN p.profile_state='grouped_on_hold' THEN 'held'
      WHEN h.profile_ref IS NOT NULL THEN 'hold_pending_indexed_doi_review'
      ELSE 'no_additional_hold' END AS replay_review_state
FROM `__BASE__.group_profiles` p
LEFT JOIN (SELECT DISTINCT profile_ref FROM `__DEST__.related_profile_reviews`) h USING(profile_ref)
