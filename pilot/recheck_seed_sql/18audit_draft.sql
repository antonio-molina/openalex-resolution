SELECT COUNT(*) AS proposed,COUNT(DISTINCT TO_JSON_STRING(STRUCT(d.w,d.k,d.ts))) AS unique_positions,
       COUNT(DISTINCT d.profile_ref) AS profiles_touched,COUNTIF(d.profile_ref!=d.reviewed_profile_ref) AS redirected,
       COUNTIF(a.profile_state IS DISTINCT FROM 'unresolved'
            OR a.profile_ref IS DISTINCT FROM d.previous_profile_ref
            OR p.profile_state IS DISTINCT FROM 'grouped' OR p.profile_ref IS DISTINCT FROM d.profile_ref
            OR r.previous_ref IS NOT NULL OR d.explanation IS NULL OR TRIM(d.explanation)='') AS invalid
FROM seed_recheck_draft d LEFT JOIN `__RELEASE__.authorship_assignments` a
 ON a.work_id=CONCAT('https://openalex.org/W',CAST(d.w AS STRING))
 AND a.source_updated_at=d.ts AND a.author_offset=d.k
LEFT JOIN `__RELEASE__.authorship_assignments` p
 ON p.work_id=CONCAT('https://openalex.org/W',CAST(d.witness.w AS STRING))
 AND p.source_updated_at=d.witness.ts AND p.author_offset=d.witness.k
LEFT JOIN `__RELEASE__.profile_redirects` r ON r.previous_ref=d.profile_ref
