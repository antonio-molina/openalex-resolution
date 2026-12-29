CREATE TEMP TABLE broader_work_keys AS
SELECT w,ANY_VALUE(ts) AS ts,COUNT(DISTINCT ts) AS versions FROM (
 SELECT w,ts FROM broader_memberships
 UNION ALL SELECT w,ts FROM broader_contests
) GROUP BY w
