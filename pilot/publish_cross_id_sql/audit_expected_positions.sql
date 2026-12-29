WITH records AS (
 SELECT CONCAT('https://openalex.org/W',p.w) AS work_id,p.ts AS source_updated_at,p.k AS author_offset,
  COALESCE(d.profile_ref,p.ref) AS profile_ref,IF(d.w IS NULL,p.state,'grouped') AS profile_state,
  d.w IS NOT NULL AS moved
 FROM `__CORPUS__` p LEFT JOIN `__DEST__.attachment_delta` d
 ON p.w=d.w AND p.k=d.k AND p.ts=d.ts AND p.ref=d.previous_ref
), hashed AS (
 SELECT *,FARM_FINGERPRINT(TO_JSON_STRING(STRUCT(work_id,source_updated_at,author_offset,profile_ref,profile_state))) AS h
 FROM records
)
SELECT COUNT(*) AS positions,COUNTIF(profile_state='grouped') AS grouped,
 COUNTIF(profile_state='grouped_on_hold') AS held,COUNTIF(profile_state='provisional') AS provisional,
 BIT_XOR(h) AS xor_hash,SUM(CAST(h AS BIGNUMERIC)) AS sum_hash
FROM hashed
