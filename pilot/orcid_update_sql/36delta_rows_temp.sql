CREATE TEMP TABLE update_delta_rows AS
SELECT d.w AS work_num,d.ts AS source_updated_at,d.k AS author_offset,d.y AS publication_year,
       s.doi,d.account AS orcid,r.authors[OFFSET(d.k)].name AS raw_name,d.canonical_name,
       a.profile_ref AS previous_profile_ref,a.profile_state AS previous_profile_state,
       d.ref AS profile_ref,d.is_new,d.reason AS reason_code,d.name_operation
FROM update_delta d
JOIN work_scope s ON d.w=s.w AND d.ts=s.ts
JOIN raw_core r ON d.w=r.w
LEFT JOIN `singular-ally-404614.openalex_resolution_sept26_replay_2014_2026_v1.authorship_assignments` a
 ON a.work_id=CONCAT('https://openalex.org/W',CAST(d.w AS STRING))
 AND a.source_updated_at=d.ts AND a.author_offset=d.k
