CREATE TEMP TABLE misalignment_published_positions AS
WITH keys AS (
 SELECT DISTINCT p.w,p.ts,o.k
 FROM misalignment_positions p CROSS JOIN UNNEST(p.observations) o
 WHERE p.coauthor_candidate AND o.account=p.account
)
SELECT a.work_id,CAST(a.source_updated_at AS STRING) AS ts,a.author_offset,a.profile_ref,a.profile_state,a.reason_code
FROM keys k JOIN `__BASE__.authorship_assignments` a
 ON a.work_id=CONCAT('https://openalex.org/W',CAST(k.w AS STRING))
 AND a.source_updated_at=k.ts AND a.author_offset=k.k
