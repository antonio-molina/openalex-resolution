CREATE TEMP TABLE rule_case_gate AS
WITH duplicate_dois AS (
 SELECT compact,s.doi
 FROM rule_positions p JOIN work_scope s USING(w) JOIN rule_accounts a USING(compact)
 GROUP BY compact,s.doi HAVING COUNT(*)>1
), pair_outcomes AS (
 SELECT w,k,COUNTIF(same_valid_raw_account AND blocked) AS protected_account_profiles,
  COUNTIF(same_valid_raw_account AND NOT blocked AND exact_full_name AND compatible_full_name) AS exact_candidates,
  COUNTIF(same_valid_raw_account AND NOT blocked AND compatible_full_name AND NOT exact_full_name) AS variant_candidates
 FROM rule_pairs GROUP BY w,k
)
SELECT t.w,t.k,t.y,
 CASE WHEN t.guard OR d.compact IS NOT NULL OR t.account_total>1 OR IFNULL(p.protected_account_profiles>0,FALSE)
       THEN 'protected_by_rule_pass'
      WHEN t.overflow THEN 'candidate_overflow'
      WHEN p.exact_candidates=1 AND t.account_total=1 AND t.account_context_complete THEN 'exact_rule_supported'
      WHEN p.variant_candidates=1 AND t.account_total=1 AND t.account_context_complete THEN 'compatible_name_shadow'
      WHEN ARRAY_LENGTH(t.refs)=0 THEN 'no_candidate'
      ELSE 'evaluate_context' END AS state,
 t.account IS NULL AS lacks_usable_orcid,t.seed_total,t.name_total
FROM rule_targets t JOIN work_scope s USING(w)
LEFT JOIN pair_outcomes p USING(w,k)
LEFT JOIN duplicate_dois d ON d.compact=t.account AND d.doi=s.doi
