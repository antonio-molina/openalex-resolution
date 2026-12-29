SELECT y,COUNT(*) AS candidates,COUNTIF(blocked) AS blocked,
 COUNTIF(seed_candidate) AS seed_candidates,COUNTIF(NOT blocked AND same_valid_raw_account) AS account_candidates
FROM rule_pairs GROUP BY y ORDER BY y DESC
