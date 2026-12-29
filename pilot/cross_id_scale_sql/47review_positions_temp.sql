CREATE TEMP TABLE xid_review_positions AS
WITH refs AS (
 SELECT DISTINCT ref FROM xid_review_cases,UNNEST([best_ref,rival_ref]) ref WHERE ref IS NOT NULL
), profile_works AS (
 SELECT p.ref,p.w,MIN(p.k) AS k,MAX(h.year) AS year
 FROM xid_positions p JOIN xid_headers h USING(w) JOIN refs r USING(ref)
 GROUP BY p.ref,p.w
), latest AS (
 SELECT 'recent' AS role,ref,w,k,CAST(NULL AS INT64) AS incoming_w,CAST(NULL AS INT64) AS incoming_k
 FROM profile_works
 QUALIFY ROW_NUMBER() OVER(PARTITION BY ref ORDER BY year DESC,w DESC,k)<=5
), witnesses AS (
 SELECT DISTINCT 'witness' AS role,c.best_ref AS ref,CAST(JSON_VALUE(proof,'$.w') AS INT64) AS w,
  CAST(JSON_VALUE(proof,'$.k') AS INT64) AS k,c.w AS incoming_w,c.k AS incoming_k
 FROM xid_review_cases c CROSS JOIN UNNEST(JSON_QUERY_ARRAY(c.proof)) proof
)
SELECT 'incoming' AS role,previous_ref AS ref,w,k,w AS incoming_w,k AS incoming_k
FROM xid_review_cases
UNION ALL SELECT * FROM latest UNION ALL SELECT * FROM witnesses
