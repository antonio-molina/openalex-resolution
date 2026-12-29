SELECT u.* FROM `__BASE__.unresolved_reasons` u
LEFT JOIN `__DEST__.assignment_delta` d ON u.work_id=CONCAT('https://openalex.org/W',CAST(d.work_num AS STRING))
 AND u.source_updated_at=d.source_updated_at AND u.author_offset=d.author_offset
 AND d.reason_code='attach_after_profile_merge'
WHERE d.work_num IS NULL
