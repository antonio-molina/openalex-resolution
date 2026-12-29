WITH input AS (
 SELECT payload,PARSE_JSON(payload) AS record FROM `__TRANSPORT__`
)
SELECT CAST(JSON_VALUE(record,'$[0]') AS INT64) AS w,
 CAST(JSON_VALUE(record,'$[1]') AS INT64) AS k,
 CAST(JSON_VALUE(record,'$[2]') AS TIMESTAMP) AS ts,
 JSON_VALUE(record,'$[3]') AS previous_ref,JSON_VALUE(record,'$[4]') AS profile_ref,
 JSON_VALUE(record,'$[5]') AS reason_code,JSON_VALUE(record,'$[12]') AS explanation,payload
FROM input
