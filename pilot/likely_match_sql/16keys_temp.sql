CREATE TEMP TABLE likely_keys AS
WITH recent AS (
 SELECT w,k,ts FROM likely_members
 QUALIFY ROW_NUMBER() OVER(PARTITION BY ref ORDER BY ts DESC,w,k)<=12
)
SELECT w,k,ts FROM likely_focal
UNION DISTINCT
SELECT b.w,b.k,b.ts FROM likely_nominees n CROSS JOIN UNNEST(n.witnesses) b
UNION DISTINCT
SELECT * FROM recent
