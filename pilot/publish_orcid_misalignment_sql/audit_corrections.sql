SELECT COUNT(*) AS positions,
 COUNT(DISTINCT TO_JSON_STRING(STRUCT(c.work_id,c.source_updated_at,c.author_offset))) AS unique_positions,
 COUNTIF(c.effective_orcid IS NOT NULL OR NULLIF(TRIM(c.raw_orcid),'') IS NULL OR c.owner_offset=c.author_offset) AS bad_orcid,
 COUNTIF(a.work_id IS NULL OR a.profile_ref IS DISTINCT FROM c.profile_ref
   OR a.profile_state IS DISTINCT FROM c.profile_state OR a.reason_code IS DISTINCT FROM c.previous_reason_code) AS mismatches,
 COUNTIF(c.profile_state='grouped') AS grouped,COUNTIF(c.profile_state='provisional') AS provisional
FROM `__DEST__.orcid_corrections` c
LEFT JOIN `__BASE__.authorship_assignments` a USING(work_id,source_updated_at,author_offset)
