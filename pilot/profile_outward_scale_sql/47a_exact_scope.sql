WITH exact_key_balance AS (
 SELECT w,k,ts,SUM(delta) AS balance FROM (
  SELECT w,k,ts,1 AS delta FROM os_core
  UNION ALL SELECT w,k,ts,-1 AS delta FROM os_final
 ) GROUP BY w,k,ts
), unique_author_works AS (
 SELECT DISTINCT w,ts FROM os_core
), work_population AS (
 SELECT COUNT(*) AS all_eligible_works,COUNTIF(a.w IS NULL) AS eligible_works_without_bylines
 FROM `__WORKS__` h LEFT JOIN unique_author_works a USING(w,ts)
), exact_population AS (
 SELECT COUNTIF(balance>0) AS lost_positions,COUNTIF(balance<0) AS added_out_of_scope_positions
 FROM exact_key_balance
)
SELECT * FROM work_population CROSS JOIN exact_population
