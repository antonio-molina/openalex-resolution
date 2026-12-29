CREATE TEMP TABLE ef_history AS
WITH wanted AS (
 SELECT DISTINCT control_ref AS ref FROM ef_incoming
 UNION DISTINCT SELECT target AS ref FROM ef_ranked
)
SELECT d.profile_ref AS ref, COUNT(*) AS n,COUNT(DISTINCT d.w) AS works,
 COUNT(DISTINCT d.account) AS accounts,MAX(d.account) AS account,LOGICAL_OR(d.held) AS held,
 ARRAY_AGG(DISTINCT d.block IGNORE NULLS ORDER BY d.block LIMIT 17) AS names,
 COUNTIF(d.previous_state='grouped') AS established_bylines,
 MIN(IF(d.previous_state='grouped',h.year,NULL)) AS first_year,
 MAX(IF(d.previous_state='grouped',h.year,NULL)) AS last_year,
 ARRAY_AGG(IF(d.previous_state='grouped',STRUCT(d.w,d.k,d.ts,d.paper,d.block,d.account),NULL)
   IGNORE NULLS ORDER BY h.published DESC,d.w DESC,d.k LIMIT 5) AS example
FROM `__DRAFT__` d JOIN wanted u ON u.ref=d.profile_ref
JOIN `__WORKS__` h USING(w,ts)
GROUP BY ref
