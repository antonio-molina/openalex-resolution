CREATE TEMP TABLE sub_groups AS
WITH winners AS (
 SELECT block,seed,kind,signal,x.ref,x.n
 FROM sub_buckets CROSS JOIN UNNEST(choices) x
 QUALIFY ROW_NUMBER() OVER(PARTITION BY x.ref ORDER BY size DESC,block,seed,kind,signal)=1
)
SELECT block,seed,kind,signal,ARRAY_AGG(ref ORDER BY n DESC,ref)[OFFSET(0)] AS survivor,
 ARRAY_AGG(ref ORDER BY ref) AS members,COUNT(*) AS source_profiles,SUM(n) AS bylines
FROM winners GROUP BY block,seed,kind,signal HAVING COUNT(*)>=2
