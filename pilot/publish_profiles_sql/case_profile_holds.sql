SELECT a.provisional_identity_ref AS profile_ref,h.case_id,h.side
FROM `singular-ally-404614.openalex_resolution_sept26_2026_v1.authorship_assignments` a
JOIN `singular-ally-404614.openalex_resolution_sept26_profiles_2014_2026_v1.multiple_orcid_holds` h USING(work_id,source_updated_at,author_offset)
WHERE a.disposition='proposed_orcid_name'
