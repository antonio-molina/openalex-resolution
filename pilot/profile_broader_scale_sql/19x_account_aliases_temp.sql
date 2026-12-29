CREATE TEMP TABLE os_account_aliases AS
WITH distinct_papers AS (
 SELECT account,ref,block,paper,
 ARRAY_AGG(STRUCT(w,k,ts) ORDER BY w DESC,k LIMIT 1)[OFFSET(0)] AS example
 FROM os_core WHERE state='grouped' AND account IS NOT NULL AND block IS NOT NULL
 GROUP BY account,ref,block,paper
)
SELECT account,ref,block,ARRAY_AGG(STRUCT(example.w,example.k,example.ts,paper)
 ORDER BY example.w DESC,example.k LIMIT 2) AS witnesses
FROM distinct_papers GROUP BY account,ref,block
