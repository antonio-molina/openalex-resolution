WITH packed AS (
 SELECT w,k,MOD(ABS(MOD(FARM_FINGERPRINT(CONCAT(CAST(w AS STRING),':',CAST(k AS STRING))),32768)),32768) AS bucket,
        TRUE AS accepted,
        JSON_ARRAY(w,k,UNIX_MICROS(ts),y,seed,TO_BASE64(FROM_HEX(previous_profile_ref)),
             TO_BASE64(FROM_HEX(profile_ref)),IF(reviewed_profile_ref=profile_ref,NULL,TO_BASE64(FROM_HEX(reviewed_profile_ref))),
             witness.w,witness.k,UNIX_MICROS(witness.ts),
             CASE name_operation WHEN 'normalized_full_name' THEN 0 WHEN 'equivalent_name_tokens' THEN 1 ELSE 2 END,
             affiliation_offset,witness.affiliation_offset,TO_BASE64(affiliation_key),target_name,peer_name) AS record
 FROM `__DEST__.assignment_delta`
 UNION ALL
 SELECT __DECLINED_WORK__,__DECLINED_OFFSET__,MOD(ABS(MOD(FARM_FINGERPRINT('__DECLINED_CASE__'),32768)),32768),FALSE,
        PARSE_JSON('__DECLINED_RECORD__')
), buckets AS (
 SELECT bucket,COUNT(*) AS positions,COUNTIF(accepted) AS approved,
        TO_HEX(SHA256(TO_JSON_STRING(ARRAY_AGG(record ORDER BY w,k)))) AS sig
 FROM packed GROUP BY bucket
)
SELECT COUNT(*) AS buckets,SUM(positions) AS positions,SUM(approved) AS approved,
       BIT_XOR(CAST(CONCAT('0x',SUBSTR(sig,1,15)) AS INT64)) AS h1,
       BIT_XOR(CAST(CONCAT('0x',SUBSTR(sig,16,15)) AS INT64)) AS h2,
       BIT_XOR(CAST(CONCAT('0x',SUBSTR(sig,31,15)) AS INT64)) AS h3,
       BIT_XOR(CAST(CONCAT('0x',SUBSTR(sig,46,15)) AS INT64)) AS h4
FROM buckets
