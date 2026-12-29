CREATE TEMP TABLE split_delta AS
WITH changed AS (
 SELECT DISTINCT previous_ref FROM draft_index WHERE previous_ref!=profile_ref
), partitions AS (
 SELECT a.previous_ref,a.profile_ref,a.profile_state,COUNT(*) AS n FROM changed c JOIN draft_index a USING(previous_ref)
 GROUP BY previous_ref,profile_ref,profile_state
)
SELECT previous_ref,SUM(n) AS total_bylines,SUM(IF(profile_ref=previous_ref,n,0)) AS retained_bylines,
       COUNT(*) AS partitions,ARRAY_AGG(STRUCT(profile_ref,profile_state,n) ORDER BY profile_ref) AS children
FROM partitions GROUP BY previous_ref HAVING COUNT(*)>1
