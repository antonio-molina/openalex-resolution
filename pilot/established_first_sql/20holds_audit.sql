SELECT COUNT(DISTINCT profile_ref) AS held_profiles,COUNT(*) AS held_bylines,
 0 AS correction_affected_profiles,0 AS proposed_clear_profiles,0 AS proposed_clear_bylines,0 AS explicit_case_error
FROM corrected_corpus WHERE profile_state='grouped_on_hold'
