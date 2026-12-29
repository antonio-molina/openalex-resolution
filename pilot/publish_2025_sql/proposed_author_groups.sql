SELECT provisional_identity_ref,disposition,COUNT(*) AS authorship_count,COUNT(DISTINCT work_id) AS work_count
FROM `singular-ally-404614.openalex_resolution_sept26_2025_v1.authorship_assignments`
WHERE disposition IN ('proposed_orcid_name','matched_2026_orcid_name')
GROUP BY provisional_identity_ref,disposition
