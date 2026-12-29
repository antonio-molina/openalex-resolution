SELECT r.*,p.state AS target_state,p.n AS target_n,p.names AS target_names,p.account AS target_account,
 (SELECT COUNT(*) FROM ct_shortlist s WHERE s.source=r.source) AS top_candidates
FROM ct_review_cases r JOIN ct_profiles p ON p.profile_ref=r.target
ORDER BY outcome,rule,source,target
