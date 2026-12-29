CREATE TEMP TABLE seed_recheck_archive AS
WITH packed AS (
 SELECT w,k,MOD(ABS(MOD(FARM_FINGERPRINT(CONCAT(CAST(w AS STRING),':',CAST(k AS STRING))),32768)),32768) AS bucket,
        decision='approved_draft' AS accepted,
        IF(decision='approved_draft',
           JSON_ARRAY(w,k,UNIX_MICROS(ts),y,seed,TO_BASE64(FROM_HEX(previous_profile_ref)),
             TO_BASE64(FROM_HEX(final_ref)),IF(profile_ref=final_ref,NULL,TO_BASE64(FROM_HEX(profile_ref))),
             witness.w,witness.k,UNIX_MICROS(witness.ts),
             CASE name_operation WHEN 'normalized_full_name' THEN 0 WHEN 'equivalent_name_tokens' THEN 1 ELSE 2 END,
             affiliation_offset,witness.affiliation_offset,TO_BASE64(affiliation_key),target_name,peer_name),
           JSON_ARRAY(w,k,UNIX_MICROS(ts),decision,TO_BASE64(FROM_HEX(published_source_ref)),
             TO_BASE64(FROM_HEX(final_ref)))) AS record
 FROM seed_recheck_decisions
)
SELECT bucket,COUNT(*) AS positions,COUNTIF(accepted) AS approved,
       TO_JSON_STRING(ARRAY_AGG(record ORDER BY w,k)) AS payload
FROM packed GROUP BY bucket
