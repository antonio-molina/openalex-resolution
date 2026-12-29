CREATE TEMP TABLE rule_context_pairs AS
SELECT p.* EXCEPT(account,candidate_account,account_total,account_context_complete),
 p.seed_candidate AND NOT p.exact_full_name AS seed_requires_corroboration
FROM rule_pairs p JOIN rule_case_gate g USING(w,k,y)
WHERE g.state IN ('evaluate_context','compatible_name_shadow') AND NOT p.blocked
