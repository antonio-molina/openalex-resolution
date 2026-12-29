SELECT strategy,COUNTIF(constraint_result='eligible') AS eligible_edges,
 COUNT(DISTINCT IF(constraint_result='eligible',a,NULL)) AS eligible_profiles,
 COUNT(DISTINCT IF(constraint_result='eligible' AND source_state='provisional',a,NULL)) AS provisional_opportunities,
 COUNT(DISTINCT IF(constraint_result='eligible' AND best.strength>=65,a,NULL)) AS strong_opportunities
FROM ar_e__R__ GROUP BY strategy ORDER BY strong_opportunities DESC,eligible_profiles DESC,strategy
