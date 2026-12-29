WITH inventory AS (
 SELECT COUNTIF(state='grouped_on_hold') AS active_held,
 COUNTIF(held AND state!='grouped_on_hold') AS other_protected,
 COUNT(*) AS positions
 FROM sub_positions
), scope AS (
 SELECT COUNT(*) AS eligible_work_versions,COUNT(DISTINCT w) AS eligible_works
 FROM `__HEADERS__`
)
SELECT * FROM inventory CROSS JOIN scope
