WITH eligible_pair AS (
 SELECT p.w,p.k,p.y
 FROM rule_pairs p
 JOIN rule_case_gate g USING(w,k,y)
 JOIN rule_accounts a ON a.compact=p.account
 WHERE g.state='evaluate_context' AND NOT p.blocked AND p.same_valid_raw_account
   AND p.account_total=1 AND p.compatible_full_name AND NOT p.exact_full_name
   AND a.unnamed=0 AND a.distinct_names=2
)
SELECT y,COUNT(*) AS additional_variant_shadow,
 COUNTIF(r.fingerprint IS NOT NULL) AS among_ai_cases
FROM eligible_pair p LEFT JOIN rule_requests r USING(w,k,y) GROUP BY y ORDER BY y DESC
