SELECT a.* REPLACE(
 IF(r.profile_ref IS NULL,a.profile_state,'grouped') AS profile_state,
 IF(r.profile_ref IS NULL,a.reason_code,r.decision) AS reason_code,
 IF(r.profile_ref IS NULL,a.evidence,TO_JSON(STRUCT(
    a.evidence AS prior_assignment_evidence,PARSE_JSON(r.review_evidence_json) AS hold_review))) AS evidence,
 IF(r.profile_ref IS NULL,a.explanation,r.final_explanation) AS explanation)
FROM `__BASE__.authorship_assignments` a
LEFT JOIN `__RELEASES__` r ON r.profile_ref=a.profile_ref
 AND a.profile_state='grouped_on_hold' AND a.reason_code=r.previous_reason_code
