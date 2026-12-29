SELECT COUNT(*) AS explicit_case_positions
FROM `__BASE__.multiple_orcid_holds` h JOIN `__BASE__.authorship_assignments` a
 USING(work_id,source_updated_at,author_offset)
JOIN `__DEST__.orcid_hold_releases` r
 ON a.profile_ref=r.profile_ref AND a.profile_state='grouped_on_hold' AND a.reason_code=r.previous_reason_code
