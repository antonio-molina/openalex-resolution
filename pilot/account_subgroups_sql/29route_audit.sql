WITH sources AS (SELECT source,COUNT(*) AS n FROM indexed_routes GROUP BY source)
SELECT COUNT(*) AS routes,COUNT(DISTINCT r.source) AS distinct_sources,COUNT(DISTINCT r.target) AS targets,
 COUNT(DISTINCT IF(r.target_state='grouped',r.target,NULL)) AS established_targets,
 COUNT(DISTINCT IF(r.target_state='provisional',r.target,NULL)) AS provisional_targets,
 SUM(r.bylines) AS moved,COUNTIF(r.target_state='grouped') AS established_routes,
 COUNTIF(r.target_state='provisional') AS provisional_routes,
 SUM(IF(r.target_state='grouped',r.bylines,0)) AS established_moves,
 SUM(IF(r.target_state='provisional',r.bylines,0)) AS provisional_moves,
 COUNTIF(s.n!=1 OR r.source=r.target OR next.source IS NOT NULL OR r.source IS NULL OR r.target IS NULL) AS invalid_route,
 COUNTIF(a.n IS DISTINCT FROM r.bylines OR b.n IS DISTINCT FROM r.target_bylines OR a.state!='provisional'
  OR b.state IS DISTINCT FROM r.target_state OR r.target_state NOT IN ('grouped','provisional')) AS invalid_state,
 COUNTIF(a.protected OR b.protected) AS protected_moves,
 COUNTIF(l.ref IS DISTINCT FROM r.source OR p.ref IS DISTINCT FROM r.target OR l.account IS DISTINCT FROM r.account
  OR p.account IS DISTINCT FROM r.account OR r.name_operation IS NULL OR r.lw=r.rw OR (LENGTH(l.doi)<=300 AND REGEXP_CONTAINS(l.doi,r'^10\.\d{4,9}/\S+$') AND l.doi=p.doi)) AS invalid_proof
FROM indexed_routes r LEFT JOIN sources s ON r.source=s.source LEFT JOIN sources next ON r.target=next.source
LEFT JOIN indexed_histories a ON r.source=a.ref LEFT JOIN indexed_histories b ON r.target=b.ref
LEFT JOIN indexed_positions l ON (r.lw,r.lk,r.lts)=(l.w,l.k,l.ts)
LEFT JOIN indexed_positions p ON (r.rw,r.rk,r.rts)=(p.w,p.k,p.ts)
