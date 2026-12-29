WITH previous AS (
 SELECT work_id,source_updated_at,author_offset,profile_ref,profile_state,reason_code
 FROM `__BASE__.authorship_assignments`
)
SELECT COUNT(*) AS bylines,
       COUNTIF(p.work_id IS NULL OR d.w IS NULL) AS missing_exact_keys,
       COUNTIF(p.profile_state='grouped_on_hold' AND (d.profile_state IS DISTINCT FROM p.profile_state
         OR d.profile_ref IS DISTINCT FROM p.profile_ref OR d.reason_code IS DISTINCT FROM p.reason_code)) AS changed_assigned_holds
FROM previous p FULL OUTER JOIN draft_index d ON p.work_id=CONCAT('https://openalex.org/W',CAST(d.w AS STRING))
 AND p.source_updated_at=d.ts AND p.author_offset=d.k
