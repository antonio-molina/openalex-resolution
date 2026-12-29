CREATE TEMP TABLE eq_account_histories AS
WITH wanted AS (
 SELECT DISTINCT item.ref FROM eq_account_frame f CROSS JOIN UNNEST(indexed) item
)
SELECT p.ref,COUNT(*) AS n,ANY_VALUE(state) AS state,COUNT(DISTINCT p.account) AS accounts,
 COUNTIF(held OR repeated OR p.block IS NULL)>0 AS guarded,
 ARRAY_AGG(STRUCT(p.w,p.k,FORMAT_TIMESTAMP('%Y-%m-%dT%H:%M:%E6SZ',p.ts,'UTC') AS ts,p.doi,
          TO_JSON_STRING([p.block,p.block,NORMALIZE(p.block,NFD)]) AS name,p.account)
   ORDER BY p.w,p.k LIMIT 128) AS members
FROM `__POSITIONS__` p JOIN wanted USING(ref) GROUP BY p.ref
