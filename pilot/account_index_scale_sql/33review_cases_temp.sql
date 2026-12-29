CREATE TEMP TABLE indexed_review_cases AS
WITH additions AS (
 SELECT account,source,target,CAST(NULL AS STRING) AS decline,r.target_state,r.bylines,r.target_bylines,
    name_operation,lw,lk,lts,rw,rk,rts
 FROM indexed_routes r
 QUALIFY ROW_NUMBER() OVER(PARTITION BY target_state ORDER BY FARM_FINGERPRINT(CONCAT('accounts-plus-v1',source)),source)<=50
), status AS (
 SELECT f.account,
  CASE WHEN f.refs=1 THEN 'single_live_profile'
       WHEN f.refs>128 OR f.positions>1024 THEN 'account_bound'
       WHEN f.guarded>0 THEN 'known_account_posting_guard'
       WHEN g.status!='score' THEN g.status
       ELSE COALESCE(JSON_VALUE(d.decision,'$.reason'),'missing_decision') END AS decline
 FROM indexed_frame f LEFT JOIN indexed_gate g USING(account) LEFT JOIN indexed_decisions d USING(account)
 WHERE f.provisionals>0
), selected AS (
 SELECT * FROM status WHERE decline!='proposed'
 QUALIFY ROW_NUMBER() OVER(PARTITION BY decline ORDER BY FARM_FINGERPRINT(CONCAT('accounts-minus-v1',account)),account)<=8
), negative AS (
 SELECT s.account,ANY_VALUE(s.decline) AS decline,
   ARRAY_AGG(IF(p.state='provisional',p.ref,NULL) IGNORE NULLS ORDER BY p.ref LIMIT 1)[SAFE_OFFSET(0)] AS source,
   ARRAY_AGG(p.ref ORDER BY IF(p.state='grouped',0,1),p.ref LIMIT 3) AS candidates
 FROM selected s JOIN indexed_postings p USING(account) GROUP BY s.account
), retained_examples AS (
 SELECT account,source,(SELECT ref FROM UNNEST(candidates) ref WITH OFFSET o WHERE ref!=source ORDER BY o LIMIT 1) AS target,
  decline,CAST(NULL AS STRING) AS target_state,CAST(NULL AS INT64) AS bylines,CAST(NULL AS INT64) AS target_bylines,CAST(NULL AS STRING) AS name_operation,
  CAST(NULL AS INT64) AS lw,CAST(NULL AS INT64) AS lk,CAST(NULL AS TIMESTAMP) AS lts,
  CAST(NULL AS INT64) AS rw,CAST(NULL AS INT64) AS rk,CAST(NULL AS TIMESTAMP) AS rts
 FROM negative ORDER BY decline,account LIMIT 100
)
SELECT * FROM additions UNION ALL SELECT * FROM retained_examples
