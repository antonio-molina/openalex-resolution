WITH digests AS (
 SELECT LOWER(SUBSTR(TO_HEX(SHA256(CAST(work_num AS STRING))),1,2)) AS shard,authorships,
 IF(affiliations='',0,1+LENGTH(affiliations)-LENGTH(REPLACE(affiliations,CHR(59),''))) AS claims,
 TO_HEX(SHA256(CONCAT(CAST(work_num AS STRING),'|',FORMAT_TIMESTAMP('%Y-%m-%dT%H:%M:%E6SZ',source_updated_at,'UTC'),'|',CAST(authorships AS STRING),
                    '|',affiliations))) AS sig
 FROM `singular-ally-404614.openalex_resolution_sept26_institutions_2014_2026_v1.work_decisions`
)
SELECT shard,COUNT(*) AS works,SUM(authorships) AS authorships,SUM(claims) AS claims,
 BIT_XOR(CAST(CONCAT('0x',SUBSTR(sig,1,15)) AS INT64)) h1,
 BIT_XOR(CAST(CONCAT('0x',SUBSTR(sig,16,15)) AS INT64)) h2,
 BIT_XOR(CAST(CONCAT('0x',SUBSTR(sig,31,15)) AS INT64)) h3,
 BIT_XOR(CAST(CONCAT('0x',SUBSTR(sig,46,15)) AS INT64)) h4
FROM digests GROUP BY shard ORDER BY shard
