SELECT decision,COUNT(*) AS accounts,SUM(targets) AS eligible_authorships
FROM update_compatible_accounts
GROUP BY decision ORDER BY accounts DESC
