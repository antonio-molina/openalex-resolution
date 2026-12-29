SELECT JSON_VALUE(decision,'$.reason') AS reason,COUNT(*) AS accounts,
 COALESCE(SUM(LAX_INT64(decision.bridges)),0) AS deferred_bridges,
 COALESCE(SUM(LAX_INT64(decision.competing)),0) AS competing_components,
 COUNTIF(ARRAY_LENGTH(JSON_QUERY_ARRAY(decision,'$.clusters'))>0) AS proposed_accounts
FROM indexed_decisions GROUP BY reason ORDER BY reason
