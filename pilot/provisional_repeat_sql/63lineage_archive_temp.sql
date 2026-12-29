CREATE TEMP TABLE repeat_lineage_archive AS
WITH lineage_records AS (
 SELECT previous_ref,TO_JSON_STRING(STRUCT('redirect' AS operation,previous_ref,profile_ref,moved_bylines)) AS record
 FROM new_redirects
 UNION ALL
 SELECT previous_ref,TO_JSON_STRING(STRUCT('split' AS operation,previous_ref,total_bylines,retained_bylines,partitions,children))
 FROM split_delta
), packed AS (
 SELECT MOD(FARM_FINGERPRINT(previous_ref) & 9223372036854775807,4096) AS bucket,previous_ref,record
 FROM lineage_records
)
SELECT bucket,COUNT(*) AS positions,COUNT(*) AS approved,CONCAT('[',STRING_AGG(record,',' ORDER BY previous_ref),']') AS payload
FROM packed GROUP BY bucket
