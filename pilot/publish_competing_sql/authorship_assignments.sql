SELECT a.work_id,a.source_updated_at,a.author_offset,
       COALESCE(d.profile_ref,a.profile_ref) AS profile_ref,
       IF(d.reason_code='attach_after_profile_merge','grouped',a.profile_state) AS profile_state,
       COALESCE(d.reason_code,a.reason_code) AS reason_code,
       IF(d.work_num IS NULL,a.evidence,PARSE_JSON(d.evidence_json)) AS evidence,
       COALESCE(d.explanation,a.explanation) AS explanation
FROM `__BASE__.authorship_assignments` a LEFT JOIN `__DEST__.assignment_delta` d
  ON a.work_id=CONCAT('https://openalex.org/W',CAST(d.work_num AS STRING))
 AND a.source_updated_at=d.source_updated_at AND a.author_offset=d.author_offset
