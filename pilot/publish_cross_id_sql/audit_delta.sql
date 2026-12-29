WITH input AS (
 SELECT d.*,PARSE_JSON(d.payload) AS record FROM `__DEST__.attachment_delta` d
)
SELECT COUNT(*) AS positions,COUNT(DISTINCT FORMAT('%d:%d',w,k)) AS unique_positions,
 CAST(BIT_XOR(CAST(CONCAT('0x',SUBSTR(TO_HEX(SHA256(payload)),1,15)) AS INT64)) AS STRING) AS fingerprint,
 SUM(BYTE_LENGTH(payload)) AS transport_bytes,
 COUNTIF(w IS NULL OR k IS NULL OR ts IS NULL OR previous_ref IS NULL OR profile_ref IS NULL
  OR previous_ref=profile_ref OR NOT STARTS_WITH(previous_ref,'scitility-provisional:')
  OR STARTS_WITH(profile_ref,'scitility-provisional:')
  OR reason_code IS NULL OR reason_code NOT IN ('recurring_distinctive_coauthor',
       'corroborating_institution_history','coauthor_and_institution_on_separate_papers')
  OR NULLIF(TRIM(explanation),'') IS NULL OR ARRAY_LENGTH(IFNULL(JSON_QUERY_ARRAY(record,'$[11]'),[]))!=2
  OR SAFE_CAST(JSON_VALUE(record,'$[6]') AS INT64)-SAFE_CAST(JSON_VALUE(record,'$[7]') AS INT64)<3
  OR JSON_VALUE(record,'$[4]') IS DISTINCT FROM profile_ref
  OR JSON_VALUE(record,'$[3]') IS DISTINCT FROM previous_ref
  OR JSON_VALUE(record,'$[12]') IS DISTINCT FROM explanation) AS invalid
FROM input
