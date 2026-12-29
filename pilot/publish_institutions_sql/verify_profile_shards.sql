WITH digests AS (
 SELECT SUBSTR(profile_ref,1,2) AS shard,
 TO_HEX(SHA256(CONCAT(profile_ref,'|',institution_id,'|',CAST(claims AS STRING),'|',CAST(works AS STRING),
                    '|',CAST(first_observed AS STRING),'|',CAST(last_observed AS STRING)))) AS sig
 FROM `singular-ally-404614.openalex_resolution_sept26_institutions_2014_2026_v1.profile_institutions`
)
SELECT shard,COUNT(*) AS pairs,
 BIT_XOR(CAST(CONCAT('0x',SUBSTR(sig,1,15)) AS INT64)) h1,
 BIT_XOR(CAST(CONCAT('0x',SUBSTR(sig,16,15)) AS INT64)) h2,
 BIT_XOR(CAST(CONCAT('0x',SUBSTR(sig,31,15)) AS INT64)) h3,
 BIT_XOR(CAST(CONCAT('0x',SUBSTR(sig,46,15)) AS INT64)) h4
FROM digests GROUP BY shard ORDER BY shard
