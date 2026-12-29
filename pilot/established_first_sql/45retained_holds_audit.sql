SELECT COUNT(*) AS held_bylines,COUNT(DISTINCT c.profile_ref) AS held_profiles,
 COUNTIF(r.previous_ref IS NOT NULL) AS moved_held_bylines,
 (SELECT COUNT(*) FROM corrected_routes r JOIN corrected_profile_evidence p ON r.previous_ref=p.profile_ref
  WHERE p.manually_separate OR p.explicit_case OR p.explicit_positions>0) AS protected_profile_moves
FROM corrected_corpus c LEFT JOIN corrected_routes r ON r.previous_ref=c.profile_ref
WHERE c.profile_state='grouped_on_hold'
