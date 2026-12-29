CREATE TEMP TABLE seed_repeat_archive AS
WITH packed AS (
 SELECT w,k,ABS(MOD(FARM_FINGERPRINT(CONCAT(CAST(w AS STRING),':',CAST(k AS STRING))),32768)) AS bucket,
        JSON_ARRAY(w,k,UNIX_MICROS(ts),y,seed,TO_BASE64(FROM_HEX(previous_profile_ref)),
             TO_BASE64(FROM_HEX(profile_ref)),NULL,witness.w,witness.k,UNIX_MICROS(witness.ts),
             CASE name_operation WHEN 'normalized_full_name' THEN 0 WHEN 'equivalent_name_tokens' THEN 1 ELSE 2 END,
             affiliation_offset,witness.affiliation_offset,TO_BASE64(affiliation_key),target_name,peer_name) AS record
 FROM p2_delta_numeric
)
SELECT bucket,COUNT(*) AS positions,COUNT(*) AS approved,
       TO_JSON_STRING(ARRAY_AGG(record ORDER BY w,k)) AS payload
FROM packed GROUP BY bucket
