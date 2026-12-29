CREATE TEMP TABLE os_merge_candidates AS
WITH losing AS (SELECT DISTINCT source FROM os_directed),
 ranked AS (
 SELECT d.*,
 ROW_NUMBER() OVER(PARTITION BY d.source ORDER BY (d.decision='common_effective_orcid') DESC,
  d.account IS NOT NULL DESC,GREATEST(d.recurring_aff,d.recurring_team) DESC,d.target_size DESC,d.target) AS chosen
 FROM os_directed d LEFT JOIN losing elsewhere ON elsewhere.source=d.target
 WHERE elsewhere.source IS NULL
)
SELECT * EXCEPT(chosen),ROW_NUMBER() OVER(PARTITION BY target ORDER BY
   (decision='common_effective_orcid') DESC,GREATEST(recurring_aff,recurring_team) DESC,source) AS strength
FROM ranked WHERE chosen=1
