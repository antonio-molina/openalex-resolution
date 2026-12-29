CREATE TEMP TABLE ar_p__R__ AS
WITH routed AS (
 SELECT COALESCE(r.b,p.ref) AS ref,p.state,p.n,p.account,p.names,p.unique_papers
 FROM ar_p__P__ p LEFT JOIN ar_y__R__ r ON r.a=p.ref
), tally AS (
 SELECT ref,IF(COUNTIF(state='grouped')>0,'grouped',ANY_VALUE(state)) AS state,SUM(n) AS n,
   MAX(account) AS account,LOGICAL_AND(unique_papers) AS unique_papers
 FROM routed GROUP BY ref
), aliases AS (
 SELECT ref,ARRAY_AGG(DISTINCT name IGNORE NULLS ORDER BY name LIMIT 17) AS names,COUNT(DISTINCT name) AS aliases
 FROM routed LEFT JOIN UNNEST(names) AS name GROUP BY ref
)
SELECT t.*,a.names,a.aliases FROM tally t JOIN aliases a USING(ref)
