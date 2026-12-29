CREATE TEMP TABLE rule_year_patterns AS
SELECT first_year,COUNT(*) AS new_patterns,COUNTIF(NOT existing_cache) AS new_uncached,
 IFNULL(SUM(IF(NOT existing_cache,284+62*candidate_count,0)),0) AS estimated_input_tokens
FROM rule_patterns GROUP BY first_year
