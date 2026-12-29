CREATE TEMP TABLE lm_work_losers AS
WITH choice AS (
 SELECT target,w,ARRAY_AGG(source ORDER BY score DESC,source LIMIT 1)[OFFSET(0)] AS best
 FROM lm_incoming GROUP BY target,w HAVING COUNT(*)>1
)
SELECT DISTINCT p.source
FROM lm_incoming p JOIN choice c USING(target,w) WHERE p.source!=c.best
