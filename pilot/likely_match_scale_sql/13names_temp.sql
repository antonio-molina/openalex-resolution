CREATE TEMP TABLE lm_names AS
SELECT ref,block,COUNT(*) AS n,COUNTIF(held) AS held,
 ARRAY_AGG(STRUCT(w,k,ts,account) ORDER BY account IS NOT NULL DESC,w DESC,k LIMIT 1)[OFFSET(0)] AS example
FROM `__POSITIONS__` GROUP BY ref,block
