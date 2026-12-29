SELECT f.cohort,COUNT(DISTINCT r.account) AS accounts_with_routes,COUNT(*) AS routes,
 COUNT(DISTINCT r.target) AS targets,SUM(r.bylines) AS moved,
 COUNTIF(r.target_state='grouped') AS established_routes,
 SUM(IF(r.target_state='grouped',r.bylines,0)) AS established_moves,
 SUM(IF(r.target_state='provisional',r.bylines,0)) AS provisional_moves,
 MAX(r.bylines) AS largest_moved_profile
FROM indexed_routes r JOIN indexed_frame f USING(account) GROUP BY cohort ORDER BY cohort
