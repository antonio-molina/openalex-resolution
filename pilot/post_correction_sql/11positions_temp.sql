CREATE TEMP TABLE corrected_positions AS
SELECT SAFE_CAST(REGEXP_EXTRACT(work_id,r'/W([0-9]+)$') AS INT64) AS w,
 author_offset AS k,source_updated_at AS ts,profile_ref,profile_state
FROM `__BASE__.authorship_assignments`
