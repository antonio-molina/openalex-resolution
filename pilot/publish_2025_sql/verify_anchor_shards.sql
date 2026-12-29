WITH rows_hashed AS (
 SELECT LOWER(SUBSTR(TO_HEX(SHA256(published_ref)),1,2)) AS shard,
 TO_HEX(SHA256(ARRAY_TO_STRING([published_ref,CAST(n_2026 AS STRING),CAST(earlier_positions AS STRING),
  CAST(accepted_2025 AS STRING),CAST(distinct_full_names AS STRING),CAST(missing_names AS STRING),
  CAST(name_or_work_conflict AS STRING),CAST(cross_year_doi AS STRING),CAST(repeated_work AS STRING)],'|'))) AS sig
 FROM `singular-ally-404614.openalex_resolution_sept26_2025_v1.anchor_review`
)
SELECT shard,COUNT(*) n,
 BIT_XOR(CAST(CONCAT('0x',SUBSTR(sig,1,15)) AS INT64)) h1,
 BIT_XOR(CAST(CONCAT('0x',SUBSTR(sig,16,15)) AS INT64)) h2,
 BIT_XOR(CAST(CONCAT('0x',SUBSTR(sig,31,15)) AS INT64)) h3,
 BIT_XOR(CAST(CONCAT('0x',SUBSTR(sig,46,15)) AS INT64)) h4
FROM rows_hashed GROUP BY shard ORDER BY shard
