CREATE TEMP TABLE seed_recheck_history AS
WITH targets AS (
 SELECT DISTINCT final_ref AS profile_ref FROM seed_recheck_scope WHERE initial_status='eligible'
)
SELECT a.profile_ref,a.work_id,SAFE_CAST(REGEXP_EXTRACT(a.work_id,r'/W([0-9]+)$') AS INT64) AS w,
       a.source_updated_at,a.author_offset,a.profile_state,
       NULLIF(REGEXP_REPLACE(LOWER(TRIM(s.doi)),r'^https?://(dx\.)?doi\.org/',''),'') AS doi,
       s.w IS NOT NULL AS exact_version,h.work_id IS NOT NULL AS explicit_hold
FROM targets t JOIN `__RELEASE__.authorship_assignments` a USING(profile_ref)
LEFT JOIN `__WORK_SCOPE__` s
 ON a.work_id=CONCAT('https://openalex.org/W',CAST(s.w AS STRING)) AND a.source_updated_at=s.ts
LEFT JOIN (SELECT DISTINCT work_id,source_updated_at,author_offset FROM `__RELEASE__.multiple_orcid_holds`) h
 USING(work_id,source_updated_at,author_offset)
