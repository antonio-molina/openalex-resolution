CREATE TEMP TABLE os_cohorts AS
WITH scope AS (
 SELECT DISTINCT source FROM os_checked WHERE constraint_result='eligible'
)
SELECT a.source,COUNT(DISTINCT target) AS target_count,ARRAY_AGG(DISTINCT target ORDER BY target LIMIT 129) AS targets
FROM os_checked a JOIN scope s USING(source)
WHERE a.rule IN ('same_effective_orcid','openalex_id_with_context','cross_id_context')
  AND a.constraint_result IN ('eligible','conflicting_effective_orcids','verified_separation')
GROUP BY source HAVING COUNT(DISTINCT target)>1
