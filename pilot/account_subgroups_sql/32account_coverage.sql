SELECT COUNT(*) AS scored_rows,COUNT(DISTINCT d.account) AS scored_accounts,COUNTIF(g.status!='score' OR g.account IS NULL) AS unexpected,
 (SELECT COUNT(*) FROM indexed_gate WHERE status='score') AS expected,
 COUNTIF(JSON_VALUE(d.decision,'$.reason') IN ('incomplete_profile_history','incomplete_account_postings','missing_direct_route_proof')) AS internal_errors
FROM indexed_decisions d LEFT JOIN indexed_gate g USING(account)
