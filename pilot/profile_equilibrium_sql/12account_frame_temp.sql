CREATE TEMP TABLE eq_account_frame AS
WITH postings AS (
 SELECT account,ref,ANY_VALUE(state) AS state,COUNT(*) AS n,COUNTIF(held OR repeated) AS guarded
 FROM `__POSITIONS__` WHERE account IS NOT NULL GROUP BY account,ref
)
SELECT account,COUNT(*) AS refs,SUM(n) AS postings,
 ARRAY_AGG(STRUCT(ref,state,n) ORDER BY ref LIMIT 128) AS indexed
FROM postings GROUP BY account
HAVING COUNT(*) BETWEEN 2 AND 128 AND SUM(n)<=1024 AND SUM(guarded)=0
  AND COUNTIF(state='provisional')>0 AND COUNTIF(state='grouped_on_hold')=0
