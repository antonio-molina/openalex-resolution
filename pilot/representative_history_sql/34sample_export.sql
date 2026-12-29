SELECT s.* EXCEPT(profile),TO_HEX(s.profile) AS published_profile,q.sensitive,
 g.state AS gate,g.name_total,g.seed_total,t.account_total,t.overflow,
 (SELECT COUNT(*) FROM rule_pairs p WHERE p.w=s.w AND p.k=s.k AND NOT p.blocked) AS eligible_candidates
FROM representative_sample s JOIN work_scope q ON q.w=s.w
LEFT JOIN rule_case_gate g ON g.w=s.w AND g.k=s.k
LEFT JOIN rule_targets t ON t.w=s.w AND t.k=s.k
ORDER BY era,has_orcid,lifecycle,draw
