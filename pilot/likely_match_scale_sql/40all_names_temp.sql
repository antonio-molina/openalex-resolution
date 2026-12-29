CREATE TEMP TABLE lm_all_names AS
WITH members AS (
 SELECT target,source AS ref FROM lm_safe
 UNION DISTINCT SELECT target,target AS ref FROM lm_safe
), tags AS (
 SELECT m.target,n
 FROM members m JOIN lm_profiles p USING(ref) CROSS JOIN UNNEST(p.names) n
)
SELECT target,COUNT(DISTINCT n) AS names,ARRAY_AGG(DISTINCT n ORDER BY n LIMIT 25) AS variants
FROM tags GROUP BY target
