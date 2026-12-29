WITH checks AS (
 SELECT SUBSTR(profile_ref,1,2) AS shard,
 TO_HEX(SHA256(ARRAY_TO_STRING([profile_ref,canonical_name,orcid,profile_state,
  CAST(origin_slice_end AS STRING),CAST(works AS STRING),CAST(authorships AS STRING),
  CAST(first_year AS STRING),CAST(last_year AS STRING),CAST(historical_authorships AS STRING),
  CAST(authorships_2025 AS STRING),CAST(authorships_2026 AS STRING),by_year_json,aliases_json],'|'))) AS sig
 FROM `singular-ally-404614.openalex_resolution_sept26_profiles_2014_2026_v1.group_profiles`
)
SELECT shard,COUNT(*) n,
 BIT_XOR(CAST(CONCAT('0x',SUBSTR(sig,1,15)) AS INT64)) h1,
 BIT_XOR(CAST(CONCAT('0x',SUBSTR(sig,16,15)) AS INT64)) h2,
 BIT_XOR(CAST(CONCAT('0x',SUBSTR(sig,31,15)) AS INT64)) h3,
 BIT_XOR(CAST(CONCAT('0x',SUBSTR(sig,46,15)) AS INT64)) h4
FROM checks GROUP BY shard ORDER BY shard
