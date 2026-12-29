WITH hashes AS (
 SELECT FARM_FINGERPRINT(TO_JSON_STRING(STRUCT(work_id,source_updated_at,author_offset,profile_ref,profile_state))) AS h
 FROM `__DEST__.authorship_assignments`
)
SELECT COUNT(*) AS positions,BIT_XOR(h) AS xor_hash,SUM(CAST(h AS BIGNUMERIC)) AS sum_hash FROM hashes
