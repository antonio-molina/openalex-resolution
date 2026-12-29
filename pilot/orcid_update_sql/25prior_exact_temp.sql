CREATE TEMP TABLE prior_exact_recheck AS
SELECT p.w,p.k,p.y,p.account,p.profile
FROM rule_case_gate g JOIN rule_pairs p USING(w,k,y)
WHERE g.state='exact_rule_supported' AND p.same_valid_raw_account AND NOT p.blocked
  AND p.exact_full_name AND p.compatible_full_name
