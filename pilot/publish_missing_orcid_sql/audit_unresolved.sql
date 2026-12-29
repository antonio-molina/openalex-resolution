SELECT COUNT(*) AS n,
       COUNTIF(u.reason_code IS NULL OR a.profile_state IS DISTINCT FROM 'unresolved') AS invalid_source,
       COUNTIF(d.work_num IS NOT NULL) AS overlaps
FROM `__DEST__.unresolved_reasons` u
LEFT JOIN `__BASE__.authorship_assignments` a USING(work_id,source_updated_at,author_offset)
LEFT JOIN `__DEST__.assignment_delta` d
   ON u.work_id=CONCAT('https://openalex.org/W',CAST(d.work_num AS STRING))
   AND u.source_updated_at=d.source_updated_at AND u.author_offset=d.author_offset
