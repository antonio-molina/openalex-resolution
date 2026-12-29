SELECT COUNT(*) AS held_profiles,SUM(d.held_bylines) AS held_bylines,
 COUNTIF(c.profile_ref IS NOT NULL) AS correction_affected_profiles,
 COUNTIF(c.clear_hold) AS proposed_clear_profiles,
 COALESCE(SUM(IF(c.clear_hold,d.held_bylines,0)),0) AS proposed_clear_bylines,
 COUNTIF(c.clear_hold AND d.explicit_case) AS explicit_case_error
FROM `__HOLD_DECISIONS__` d JOIN `__BASE__.group_profiles` p USING(profile_ref)
LEFT JOIN corrected_hold_recheck c USING(profile_ref)
WHERE p.profile_state='grouped_on_hold' OR p.replay_review_state IN ('held','hold_pending_indexed_doi_review')
