WITH historical AS (
 SELECT work_id,source_updated_at,author_offset,profile_state,profile_ref,reason_code,explanation
 FROM `__BASE__.authorship_assignments` WHERE profile_state IN ('held','grouped_on_hold')
)
SELECT COUNTIF(a.profile_state='grouped_on_hold') AS linked_holds,
       COUNTIF(a.profile_state='held') AS previously_standalone_holds,
       COUNTIF(a.profile_state='grouped_on_hold' AND (b.profile_ref IS DISTINCT FROM a.profile_ref
         OR b.profile_state IS DISTINCT FROM a.profile_state OR b.reason_code IS DISTINCT FROM a.reason_code
         OR b.explanation IS DISTINCT FROM a.explanation)) AS changed_linked_holds,
       COUNTIF(b.work_id IS NULL) AS missing_byline
FROM historical a LEFT JOIN `__DEST__.authorship_assignments` b USING(work_id,source_updated_at,author_offset)
