WITH encoded AS (
 SELECT bucket,positions,approved,TO_HEX(SHA256(payload)) AS sig
 FROM seed_recheck_archive
)
SELECT COUNT(*) AS buckets,SUM(positions) AS positions,SUM(approved) AS approved,
       BIT_XOR(CAST(CONCAT('0x',SUBSTR(sig,1,15)) AS INT64)) AS h1,
       BIT_XOR(CAST(CONCAT('0x',SUBSTR(sig,16,15)) AS INT64)) AS h2,
       BIT_XOR(CAST(CONCAT('0x',SUBSTR(sig,31,15)) AS INT64)) AS h3,
       BIT_XOR(CAST(CONCAT('0x',SUBSTR(sig,46,15)) AS INT64)) AS h4
FROM encoded
