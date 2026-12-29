SELECT f.cohort,JSON_VALUE(d.decision,'$.reason') AS reason,COUNT(*) AS accounts,
 COALESCE(SUM(LAX_INT64(d.decision.competing)),0) AS competing_components,
 COALESCE(SUM(LAX_INT64(d.decision.ambiguous_bridges)),0) AS ambiguous_bridges,
 COALESCE(SUM(LAX_INT64(d.decision.collision_profiles)),0) AS collision_profiles,
 COUNTIF(LAX_BOOL(d.decision.attachment_bound)) AS established_search_bounded,
 COUNTIF(ARRAY_LENGTH(JSON_QUERY_ARRAY(d.decision,'$.clusters'))>0) AS proposed_accounts
FROM indexed_decisions d JOIN indexed_frame f USING(account)
GROUP BY cohort,reason ORDER BY cohort,reason
