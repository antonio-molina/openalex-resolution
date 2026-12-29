CREATE TEMP TABLE indexed_review_cases AS
WITH additions AS (
 SELECT r.account,f.cohort,r.source,r.target,CAST(NULL AS STRING) AS decline,r.target_state,r.bylines,r.target_bylines,
    name_operation,lw,lk,lts,rw,rk,rts
 FROM indexed_routes r JOIN indexed_frame f USING(account)
 QUALIFY ROW_NUMBER() OVER(PARTITION BY f.cohort,r.target_state
   ORDER BY FARM_FINGERPRINT(CONCAT('subgroups-plus-v1',r.source)),r.source)<=25
), status AS (
 SELECT g.account,g.cohort,
  CASE WHEN g.status!='score' THEN g.status ELSE COALESCE(JSON_VALUE(d.decision,'$.reason'),'missing_decision') END AS decline
 FROM indexed_gate g LEFT JOIN indexed_decisions d USING(account)
 WHERE g.provisionals>0
), selected AS (
 SELECT * FROM status WHERE decline!='proposed'
 QUALIFY ROW_NUMBER() OVER(PARTITION BY cohort,decline
  ORDER BY FARM_FINGERPRINT(CONCAT('subgroups-minus-v1',account)),account)<=8
), negative AS (
 SELECT s.account,ANY_VALUE(s.cohort) AS cohort,ANY_VALUE(s.decline) AS decline,
   ARRAY_AGG(IF(p.state='provisional',p.ref,NULL) IGNORE NULLS ORDER BY p.ref LIMIT 1)[SAFE_OFFSET(0)] AS source,
   ARRAY_AGG(p.ref ORDER BY IF(p.state='grouped',0,1),p.ref LIMIT 3) AS candidates
 FROM selected s JOIN indexed_postings p USING(account) GROUP BY s.account
), retained_examples AS (
 SELECT account,cohort,source,(SELECT ref FROM UNNEST(candidates) ref WITH OFFSET o WHERE ref!=source ORDER BY o LIMIT 1) AS target,
  decline,CAST(NULL AS STRING) AS target_state,CAST(NULL AS INT64) AS bylines,CAST(NULL AS INT64) AS target_bylines,
  CAST(NULL AS STRING) AS name_operation,
  CAST(NULL AS INT64) AS lw,CAST(NULL AS INT64) AS lk,CAST(NULL AS TIMESTAMP) AS lts,
  CAST(NULL AS INT64) AS rw,CAST(NULL AS INT64) AS rk,CAST(NULL AS TIMESTAMP) AS rts
 FROM negative ORDER BY decline,cohort,account LIMIT 100
)
SELECT * FROM additions UNION ALL SELECT * FROM retained_examples
