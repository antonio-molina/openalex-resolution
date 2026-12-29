SELECT strategy,best.reason AS rule,COUNT(*) AS routes,SUM(source_n) AS bylines,
 COUNTIF(source_state='provisional') AS provisional_routes,
 SUM(IF(source_state='provisional' AND target_state='grouped',source_n,0)) AS newly_established_bylines
FROM ar_y__R__ GROUP BY strategy,rule ORDER BY routes DESC,strategy,rule
