SELECT outcome,COUNT(*) AS cases FROM os_decisions GROUP BY outcome
ORDER BY cases DESC,outcome
