CREATE TEMP TABLE account_flags AS
SELECT compact, COUNT(*) n,COUNT(DISTINCT block) names,COUNTIF(block IS NULL) missing_names,
 COUNT(*)>COUNT(DISTINCT id) repeated_work,COUNT(DISTINCT seed) distinct_seeds
FROM account_positions GROUP BY compact
