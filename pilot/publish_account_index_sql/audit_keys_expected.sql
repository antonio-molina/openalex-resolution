WITH expected_positions AS (
 SELECT CONCAT('https://openalex.org/W',CAST(c.w AS STRING)) AS work_id,c.ts AS source_updated_at,c.k AS author_offset,
 COALESCE(r.target,c.ref) AS profile_ref,COALESCE(r.target_state,c.state) AS profile_state
 FROM `__DRAFT_CORPUS__` c LEFT JOIN `__DEST__.account_merge_routes` r ON r.source=c.ref
), hashes AS (
 SELECT FARM_FINGERPRINT(TO_JSON_STRING(STRUCT(work_id,source_updated_at,author_offset,profile_ref,profile_state))) AS h
 FROM expected_positions
)
SELECT COUNT(*) AS positions,BIT_XOR(h) AS xor_hash,SUM(CAST(h AS BIGNUMERIC)) AS sum_hash FROM hashes
