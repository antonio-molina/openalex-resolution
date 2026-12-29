CREATE TEMP TABLE lm_profiles AS
SELECT ref,COUNT(*) AS n,ANY_VALUE(state) AS state,MAX(account) AS account,
 COUNT(DISTINCT account) AS account_count,COUNT(DISTINCT block) AS name_count,
 ARRAY_AGG(DISTINCT block IGNORE NULLS ORDER BY block LIMIT 17) AS names,
 COUNT(DISTINCT w)=COUNT(*) AS unique_works,
 ARRAY_AGG(STRUCT(w,k,ts,block,CAST(NULL AS INT64) AS seed,account,paper) ORDER BY account IS NOT NULL DESC,w DESC,k LIMIT 1)[OFFSET(0)] AS example
FROM lm_positions GROUP BY ref
