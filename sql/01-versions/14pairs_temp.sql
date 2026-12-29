CREATE TEMP TABLE pairs AS
WITH d AS (
 SELECT id,ARRAY_AGG(v ORDER BY ts) rows_v FROM versions v GROUP BY id HAVING COUNT(*)=2
)
SELECT id,rows_v[OFFSET(0)] older,rows_v[OFFSET(1)] newer
FROM d
