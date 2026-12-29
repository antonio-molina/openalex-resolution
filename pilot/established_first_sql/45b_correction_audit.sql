SELECT COUNT(*) AS corrections,COUNTIF(p.w IS NULL OR NOT p.corrected OR p.account IS NOT NULL
 OR a.effective_orcid IS NOT NULL OR a.profile_ref IS DISTINCT FROM p.profile_ref) AS evidence_error,
 COUNTIF(COALESCE(r.survivor,a.profile_ref)=COALESCE(o.survivor,a.owner_profile_ref)) AS owner_collision
FROM `__BASE__.orcid_corrections` a
LEFT JOIN corrected_corpus p ON a.work_id=CONCAT('https://openalex.org/W',CAST(p.w AS STRING))
 AND a.author_offset=p.k AND a.source_updated_at=p.ts
LEFT JOIN corrected_routes r ON r.previous_ref=a.profile_ref
LEFT JOIN corrected_routes o ON o.previous_ref=a.owner_profile_ref
