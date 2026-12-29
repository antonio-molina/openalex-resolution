SELECT work_id,source_updated_at,author_offset,profile_ref AS prior_profile_ref,
       reason_code AS prior_reason_code,explanation AS prior_explanation
FROM `__BASE__.authorship_assignments` WHERE profile_state='held'
