CREATE TEMP TABLE os_profiles AS
SELECT ref,COUNT(*) AS n,COUNT(DISTINCT w) AS works,COUNT(DISTINCT paper) AS papers,
 COUNT(DISTINCT account) AS account_count,MAX(account) AS account,
 ARRAY_AGG(DISTINCT block IGNORE NULLS ORDER BY block LIMIT 17) AS names,
 COUNT(DISTINCT block) AS name_count,ANY_VALUE(state) AS state,COUNT(DISTINCT state) AS states,
 ARRAY_AGG(STRUCT(w,k,ts,paper,block,account) ORDER BY w DESC,k LIMIT 1)[OFFSET(0)] AS example
FROM os_core GROUP BY ref
