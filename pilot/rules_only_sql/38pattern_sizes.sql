SELECT candidate_count,COUNT(*) AS patterns,COUNTIF(existing_cache) AS cached,SUM(requests) AS cases
FROM rule_patterns GROUP BY candidate_count ORDER BY candidate_count
