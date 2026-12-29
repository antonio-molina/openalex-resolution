SELECT e.y,
 CASE WHEN d.w IS NOT NULL THEN 'prepared'
      WHEN o.status IS DISTINCT FROM 'eligible_occurrence' THEN IFNULL(o.status,'missing')
      ELSE IFNULL(p.decision,'missing_account_plan') END AS result,
 COUNT(*) AS positions
FROM prior_exact_recheck e
LEFT JOIN update_delta d ON e.w=d.w AND e.k=d.k
LEFT JOIN update_occurrences o ON e.w=o.w AND e.k=o.k AND e.account=o.account
LEFT JOIN update_compatible_accounts p ON e.account=p.account
GROUP BY e.y,result ORDER BY e.y DESC,result
