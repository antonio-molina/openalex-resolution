SELECT COUNT(*) AS positions,COUNTIF(b.reason_code='hold_importer_doi_only') AS doi_only_positions,
       COUNTIF(a.profile_ref IS DISTINCT FROM b.profile_ref OR a.profile_state IS DISTINCT FROM b.profile_state
               OR a.reason_code IS DISTINCT FROM b.reason_code OR a.explanation IS DISTINCT FROM b.explanation) AS mismatches
FROM `__BASE__.authorship_assignments` b
LEFT JOIN `__DEST__.authorship_assignments` a USING(work_id,source_updated_at,author_offset)
WHERE b.profile_state IN ('held','grouped_on_hold')
