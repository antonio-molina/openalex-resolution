SELECT a.* REPLACE(
 IF(d.work_id IS NULL,a.profile_ref,d.profile_ref) AS profile_ref,
 IF(d.work_id IS NULL,a.reason_code,d.reason_code) AS reason_code,
 IF(d.work_id IS NULL,a.evidence,JSON_REMOVE(PARSE_JSON(d.evidence_json),'$.explanation')) AS evidence,
 IF(d.work_id IS NULL,a.explanation,JSON_VALUE(d.evidence_json,'$.explanation')) AS explanation)
FROM `__BASE__.authorship_assignments` a
LEFT JOIN `__DEST__.assignment_delta` d
 ON d.work_id=a.work_id AND d.source_updated_at=a.source_updated_at
 AND d.author_offset=a.author_offset AND d.previous_ref=a.profile_ref AND a.profile_state='grouped'
