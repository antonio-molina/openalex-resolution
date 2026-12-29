SELECT COUNT(*) AS positions,
       COUNTIF(a.profile_state IS DISTINCT FROM 'held'
            OR a.profile_ref IS DISTINCT FROM b.profile_ref
            OR a.reason_code IS DISTINCT FROM 'hold_importer_doi_only'
            OR a.explanation IS DISTINCT FROM b.explanation) AS mismatches
FROM `__BASE__.authorship_assignments` b
LEFT JOIN `__DEST__.authorship_assignments` a USING(work_id,source_updated_at,author_offset)
WHERE b.reason_code='hold_importer_doi_only'
