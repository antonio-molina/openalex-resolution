SELECT s.decision,COUNT(*) AS cases,COUNTIF(r.source IS NOT NULL) AS selected
FROM os_merge_scores s LEFT JOIN os_merges r ON r.a=s.a AND r.b=s.b
GROUP BY s.decision ORDER BY cases DESC,s.decision
