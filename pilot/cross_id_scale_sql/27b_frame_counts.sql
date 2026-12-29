SELECT gate,COUNT(*) AS bylines,SUM(IF(gate='score',candidates,0)) AS expected_candidate_scores
FROM (__SCOPE_UNION__) GROUP BY gate ORDER BY gate
