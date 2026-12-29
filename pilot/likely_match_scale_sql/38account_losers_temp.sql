CREATE TEMP TABLE lm_account_losers AS
WITH choice AS (
 SELECT target,COALESCE(MAX(best.target_account),
  ARRAY_AGG(best.source_account IGNORE NULLS ORDER BY best.score DESC,best.source_n DESC,source LIMIT 1)[SAFE_OFFSET(0)]) AS owner
 FROM lm_rooted r LEFT JOIN lm_work_losers w USING(source) WHERE w.source IS NULL
 GROUP BY target
)
SELECT r.source FROM lm_rooted r JOIN choice USING(target)
WHERE r.best.source_account IS NOT NULL AND owner IS NOT NULL AND r.best.source_account!=owner
