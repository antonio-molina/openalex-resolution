SELECT decision,COUNT(*) AS accounts,SUM(positions) AS bylines,SUM(profiles) AS profile_observations
FROM corrected_account_screen GROUP BY decision ORDER BY accounts DESC
