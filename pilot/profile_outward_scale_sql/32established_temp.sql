CREATE TEMP TABLE os_established AS
WITH refs AS (
 SELECT COALESCE(r.target,p.ref) AS ref,p.n,p.account,p.names FROM os_profiles p
 LEFT JOIN os_merges r ON r.source=p.ref WHERE p.state='grouped'
), counts AS (
 SELECT ref,SUM(n) AS n,COUNT(DISTINCT account) AS account_count,MAX(account) AS account
 FROM refs GROUP BY ref
), names AS (
 SELECT ref,ARRAY_AGG(DISTINCT val IGNORE NULLS ORDER BY val LIMIT 33) AS names,COUNT(DISTINCT val) AS name_count
 FROM refs LEFT JOIN UNNEST(names) val GROUP BY ref
)
SELECT c.*,n.names,n.name_count FROM counts c JOIN names n USING(ref)
