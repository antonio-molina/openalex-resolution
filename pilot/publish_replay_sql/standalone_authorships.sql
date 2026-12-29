SELECT work_id,source_updated_at,author_offset,slice_end,disposition,profile_state,profile_ref
FROM `__DEST__.authorship_assignments`
WHERE disposition NOT IN ('proposed_orcid_name','matched_2025_orcid_name','matched_2026_orcid_name')
