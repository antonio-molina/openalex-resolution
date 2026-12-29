SELECT a.* REPLACE(
 IF(h.profile_ref IS NULL,a.profile_state,'grouped') AS profile_state,
 IF(h.profile_ref IS NULL,a.reason_code,h.new_reason_code) AS reason_code,
 CASE WHEN c.work_id IS NOT NULL THEN TO_JSON(STRUCT(
    a.evidence AS prior_assignment_evidence,
    STRUCT(c.raw_orcid AS raw_orcid,c.effective_orcid AS effective_orcid,
           'excluded_verified_coauthor_misalignment' AS disposition,
           c.owner_profile_ref AS account_owner_profile_ref,c.owner_offset AS owner_author_offset,
           PARSE_JSON(c.proof_json) AS public_evidence) AS orcid_correction))
  WHEN h.profile_ref IS NOT NULL THEN TO_JSON(STRUCT(
     a.evidence AS prior_assignment_evidence,PARSE_JSON(h.proof_json) AS hold_review))
  ELSE a.evidence END AS evidence,
 COALESCE(c.final_explanation,h.final_explanation,a.explanation) AS explanation)
FROM `__BASE__.__ASSIGNMENTS__` a
LEFT JOIN `__DEST__.orcid_corrections` c USING(work_id,source_updated_at,author_offset)
LEFT JOIN `__DEST__.orcid_hold_releases` h ON h.profile_ref=a.profile_ref
 AND a.profile_state='grouped_on_hold' AND a.reason_code=h.previous_reason_code
