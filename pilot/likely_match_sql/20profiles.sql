SELECT TO_JSON_STRING(STRUCT(ref,ANY_VALUE(state) AS state,COUNT(*) AS size,
 ARRAY_AGG(DISTINCT account IGNORE NULLS) AS accounts,
 ARRAY_AGG(DISTINCT block IGNORE NULLS ORDER BY block LIMIT 129) AS names,
 COUNT(DISTINCT block) AS name_count, COUNTIF(held) AS held)) AS payload
FROM likely_members GROUP BY ref
