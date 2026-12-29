SELECT outcome,state,COUNT(*) AS nodes,SUM(n) AS bylines
FROM lm_decisions GROUP BY outcome,state ORDER BY outcome,state
