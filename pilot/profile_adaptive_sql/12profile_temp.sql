CREATE TEMP TABLE ar_p00 AS
SELECT ref,ANY_VALUE(state) AS state,COUNT(*) AS n,MAX(account) AS account,
 ARRAY_AGG(DISTINCT block IGNORE NULLS ORDER BY block LIMIT 17) AS names,
 COUNT(DISTINCT block) AS aliases,COUNT(DISTINCT paper)=COUNT(*) AS unique_papers
FROM ar_base GROUP BY ref
