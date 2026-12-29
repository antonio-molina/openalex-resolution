SELECT (SELECT COUNT(*) FROM rule_requests) AS cases,
 COUNT(*) AS unique_requests,SUM(requests) AS pattern_cases,
 COUNTIF(existing_cache) AS matching_existing_cache,
 COUNTIF(NOT existing_cache) AS unique_uncached,
 SUM(IF(NOT existing_cache,284+62*candidate_count,0)) AS estimated_input_tokens
FROM rule_patterns
