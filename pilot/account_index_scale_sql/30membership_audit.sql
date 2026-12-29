WITH combined AS (
 SELECT source AS ref,target FROM indexed_routes
 UNION DISTINCT SELECT target AS ref,target FROM indexed_routes
), positions AS (
 SELECT c.ref,c.target,p.w,p.account,p.doi FROM combined c JOIN indexed_positions p USING(ref)
), work_conflicts AS (
 SELECT target,w FROM positions GROUP BY target,w HAVING COUNT(*)>1
), doi_conflicts AS (
 SELECT target,doi FROM positions WHERE LENGTH(doi)<=300 AND REGEXP_CONTAINS(doi,r'^10\.\d{4,9}/\S+$') GROUP BY target,doi HAVING COUNT(DISTINCT ref)>1
), account_conflicts AS (
 SELECT target FROM positions GROUP BY target HAVING COUNT(DISTINCT account)!=1
)
SELECT (SELECT COUNT(*) FROM positions) AS participating_bylines,
 (SELECT SUM(n) FROM combined JOIN indexed_histories USING(ref)) AS expected_positions,
 (SELECT COUNT(*) FROM work_conflicts) AS work_conflicts,
 (SELECT COUNT(*) FROM doi_conflicts) AS doi_conflicts,
 (SELECT COUNT(*) FROM account_conflicts) AS account_conflicts
