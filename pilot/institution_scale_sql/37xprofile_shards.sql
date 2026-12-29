WITH digests AS (
 SELECT SUBSTR(profile_ref,1,2) AS shard,
 TO_HEX(SHA256(CONCAT(profile_ref,'|',institution_id,'|',CAST(claims AS STRING),'|',CAST(works AS STRING),
                    '|',first_observed,'|',last_observed))) AS sig
 FROM profile_institutions
)
SELECT shard,COUNT(*) AS pairs,
 BIT_XOR(CAST(CONCAT('0x',SUBSTR(sig,1,15)) AS INT64)) h1,
 BIT_XOR(CAST(CONCAT('0x',SUBSTR(sig,16,15)) AS INT64)) h2,
 BIT_XOR(CAST(CONCAT('0x',SUBSTR(sig,31,15)) AS INT64)) h3,
 BIT_XOR(CAST(CONCAT('0x',SUBSTR(sig,46,15)) AS INT64)) h4
FROM digests GROUP BY shard ORDER BY shard
