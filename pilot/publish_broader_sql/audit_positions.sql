WITH candidate AS (
 SELECT work_id,source_updated_at,author_offset,profile_ref,profile_state
 FROM `__DEST__.authorship_assignments`
), expected AS (
 SELECT CONCAT('https://openalex.org/W',w) AS work_id,ts AS source_updated_at,k AS author_offset,profile_ref,state AS profile_state,account
 FROM `__EXPECTED__`
)
SELECT COUNT(*) AS positions,COUNTIF(c.profile_state='grouped_on_hold') AS held,
 COUNTIF(c.profile_state='provisional') AS provisional,
 COUNTIF(c.profile_state='provisional' AND e.account IS NULL) AS pending_missing_orcid,
 COUNTIF(c.profile_ref IS DISTINCT FROM e.profile_ref OR c.profile_state IS DISTINCT FROM e.profile_state) AS invalid
FROM candidate c FULL OUTER JOIN expected e USING(work_id,source_updated_at,author_offset)
