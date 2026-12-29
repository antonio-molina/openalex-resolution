CREATE TEMP TABLE hold_bylines AS
SELECT SAFE_CAST(REGEXP_EXTRACT(work_id,r'/W([0-9]+)$') AS INT64) AS w,
 author_offset AS k,source_updated_at AS ts,profile_ref,reason_code
FROM `__BASE__.authorship_assignments`
WHERE profile_state='grouped_on_hold'
