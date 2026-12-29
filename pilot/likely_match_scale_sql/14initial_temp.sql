CREATE TEMP TABLE lm_initial AS
SELECT ref,SUM(n) AS n,SUM(held) AS held,COUNT(block) AS names,
 ARRAY_AGG(STRUCT(block,n,example) ORDER BY example.account IS NOT NULL DESC,n DESC,block LIMIT 1)[OFFSET(0)] AS core,
 ARRAY_AGG(block IGNORE NULLS ORDER BY example.account IS NOT NULL DESC,n DESC,block LIMIT 17) AS aliases
FROM lm_names GROUP BY ref
