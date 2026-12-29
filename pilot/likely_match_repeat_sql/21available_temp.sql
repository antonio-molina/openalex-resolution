CREATE TEMP TABLE lm_available AS
SELECT a.source,ARRAY_AGG((SELECT AS STRUCT a.* EXCEPT(source,constraint_result))
 ORDER BY a.score DESC,a.target_n DESC,a.target LIMIT 3) AS choices
FROM lm_mapped a LEFT JOIN lm_direct_conflicts c USING(source,target)
WHERE a.constraint_result='eligible' AND c.source IS NULL
GROUP BY a.source
