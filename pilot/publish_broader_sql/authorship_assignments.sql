SELECT a.* REPLACE(
 COALESCE(d.profile_ref,a.profile_ref) AS profile_ref,
 COALESCE(d.profile_state,a.profile_state) AS profile_state,
 COALESCE(d.reason_code,a.reason_code) AS reason_code,
 COALESCE(d.evidence,a.evidence) AS evidence,
 COALESCE(d.explanation,a.explanation) AS explanation)
FROM `__BASE__.authorship_assignments` a
LEFT JOIN `__DEST__.assignment_delta` d USING(work_id,source_updated_at,author_offset)
