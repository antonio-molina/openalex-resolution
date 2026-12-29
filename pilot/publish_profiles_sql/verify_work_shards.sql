WITH rows_hashed AS (
 SELECT slice_end,LOWER(SUBSTR(TO_HEX(SHA256(work_id)),1,2)) AS shard,
 LENGTH(dispositions) AS positions,LOWER(TO_HEX(SHA256(CONCAT(work_id,'|',
 FORMAT_TIMESTAMP('%Y-%m-%dT%H:%M:%E6SZ',source_updated_at,'UTC'),'|',dispositions,'|',group_refs_hex)))) AS sig
 FROM `singular-ally-404614.openalex_resolution_sept26_profiles_2014_2026_v1.work_versions`
)
SELECT slice_end,shard,COUNT(*) works,SUM(positions) positions,COUNTIF(positions=0) empty,
 BIT_XOR(CAST(CONCAT('0x',SUBSTR(sig,1,15)) AS INT64)) h1,
 BIT_XOR(CAST(CONCAT('0x',SUBSTR(sig,16,15)) AS INT64)) h2,
 BIT_XOR(CAST(CONCAT('0x',SUBSTR(sig,31,15)) AS INT64)) h3,
 BIT_XOR(CAST(CONCAT('0x',SUBSTR(sig,46,15)) AS INT64)) h4
FROM rows_hashed GROUP BY slice_end,shard ORDER BY slice_end,shard
