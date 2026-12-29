CREATE TEMP TABLE lm_report_cases AS
WITH positive AS (
 SELECT source,target,rule AS outcome,witness.l AS incoming,witness.r AS supporting,witness_profile AS support_ref,
   explanation,score,runner_score,source_state AS state
 FROM lm_routes
 QUALIFY ROW_NUMBER() OVER(PARTITION BY rule ORDER BY FARM_FINGERPRINT(CONCAT('likely-positive:',source)))<=34
), negative AS (
 SELECT ref AS source,best.target AS target,outcome,
  COALESCE(best.witness.l,STRUCT(example.w AS w,example.k AS k,example.ts AS ts,example.block AS block,
                               example.seed AS seed,example.account AS account,example.paper AS paper)) AS incoming,
  best.witness.r AS supporting,best.target AS support_ref,CAST(NULL AS STRING) AS explanation,best.score AS score,
  CAST(NULL AS INT64) AS runner_score,state
 FROM lm_decisions WHERE outcome!='profile_addition'
 QUALIFY ROW_NUMBER() OVER(PARTITION BY outcome ORDER BY FARM_FINGERPRINT(CONCAT('likely-negative:',ref)))<=10
)
SELECT 'addition' AS panel,* FROM positive
UNION ALL SELECT 'retained' AS panel,* FROM negative
