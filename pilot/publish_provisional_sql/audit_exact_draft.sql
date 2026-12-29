WITH reviewed AS (
  SELECT CONCAT('https://openalex.org/W',CAST(w AS STRING)) AS work_id,ts AS source_updated_at,
         k AS author_offset,profile_ref,profile_state,reason_code
  FROM `__INDEX__`
)
SELECT COUNT(*) AS positions,
       COUNTIF(a.work_id IS NULL OR b.work_id IS NULL OR a.profile_ref IS DISTINCT FROM b.profile_ref
          OR a.profile_state IS DISTINCT FROM b.profile_state OR a.reason_code IS DISTINCT FROM b.reason_code) AS mismatches
FROM reviewed a FULL OUTER JOIN `__DEST__.authorship_assignments` b USING(work_id,source_updated_at,author_offset)
