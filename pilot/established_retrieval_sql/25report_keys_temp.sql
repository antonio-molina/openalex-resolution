CREATE TEMP TABLE ef_report_keys AS
WITH panel AS (
 SELECT j.*,ROW_NUMBER() OVER(PARTITION BY
  IF(result IN ('newly_established','unchanged_already_established'),'addition','retained'),
  result,period,account_stratum ORDER BY sample_rank,w,k) AS panel_rank
 FROM ef_joint j
), selected AS (
 SELECT * FROM panel
 WHERE result IN ('newly_established','unchanged_already_established')
 QUALIFY ROW_NUMBER() OVER(ORDER BY panel_rank,result,period,account_stratum,sample_rank,w,k)<=100
), rejected AS (
 SELECT * FROM panel
 WHERE result NOT IN ('newly_established','unchanged_already_established')
 QUALIFY ROW_NUMBER() OVER(ORDER BY panel_rank,result,period,account_stratum,sample_rank,w,k)<=100
), shown AS (
 SELECT * FROM selected UNION ALL SELECT * FROM rejected
), candidates AS (
 SELECT IF(result='unchanged_already_established',control_ref,best.target) AS ref FROM shown
 UNION DISTINCT SELECT runner.target FROM shown WHERE result!='unchanged_already_established'
), history AS (
 SELECT h.ref,x.w,x.k,x.ts FROM ef_history h JOIN candidates c USING(ref) CROSS JOIN UNNEST(h.example) x
), witnesses AS (
 SELECT j.best.target AS ref,x.w,x.k,x.ts FROM ef_joint j,UNNEST(j.best.witnesses) x
 WHERE j.result='newly_established'
 UNION DISTINCT SELECT IF(j.result='unchanged_already_established',j.control_ref,j.best.target),x.w,x.k,x.ts
 FROM shown j,UNNEST(j.best.witnesses) x
 UNION DISTINCT SELECT j.runner.target,x.w,x.k,x.ts FROM shown j,UNNEST(j.runner.witnesses) x
 UNION DISTINCT SELECT j.control_ref,r.witness.r.w,r.witness.r.k,r.witness.r.ts
 FROM ef_joint j JOIN `__ROUTES__` r ON r.source=j.source AND r.target=j.control_ref
 WHERE j.result='unchanged_already_established'
)
SELECT DISTINCT w,k,ts,ref FROM (
 SELECT w,k,ts,source AS ref FROM ef_joint WHERE result IN ('newly_established','unchanged_already_established')
 UNION ALL SELECT w,k,ts,source FROM shown
 UNION ALL SELECT w,k,ts,ref FROM history
 UNION ALL SELECT w,k,ts,ref FROM witnesses
) WHERE w IS NOT NULL
