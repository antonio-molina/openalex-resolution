CREATE TEMP TABLE eligible_groups AS
SELECT compact,ANY_VALUE(block) block,COUNT(*) n,COUNT(DISTINCT id) works,
 COUNT(DISTINCT seed) distinct_seeds,COUNTIF(seed IS NULL) missing_seeds,COUNT(DISTINCT doi) dois
FROM classified_account
WHERE status='eligible_account'
GROUP BY compact HAVING COUNT(*)>1
