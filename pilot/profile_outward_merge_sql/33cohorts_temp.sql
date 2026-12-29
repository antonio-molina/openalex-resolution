CREATE TEMP TABLE po_merge_cohorts AS
SELECT source,ARRAY_AGG(DISTINCT target ORDER BY target LIMIT 25) AS targets,COUNT(DISTINCT target) AS target_count,
 COUNT(DISTINCT TO_JSON_STRING(STRUCT(w,k,ts))) AS incoming_positions
FROM po_merge_candidate_routes GROUP BY source HAVING COUNT(DISTINCT target)>1
