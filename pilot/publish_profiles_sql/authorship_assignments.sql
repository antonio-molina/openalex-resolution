WITH released AS (
 SELECT 2024 AS slice_end,work_id,source_updated_at,author_offset,disposition,provisional_identity_ref AS profile_ref
 FROM `singular-ally-404614.openalex_resolution_sept26_2014_2024_v1.authorship_assignments`
 UNION ALL
 SELECT 2025 AS slice_end,work_id,source_updated_at,author_offset,disposition,provisional_identity_ref AS profile_ref
 FROM `singular-ally-404614.openalex_resolution_sept26_2025_v1.authorship_assignments`
 UNION ALL
 SELECT 2026 AS slice_end,work_id,source_updated_at,author_offset,disposition,provisional_identity_ref AS profile_ref
 FROM `singular-ally-404614.openalex_resolution_sept26_2026_v1.authorship_assignments`
), case_positions AS (
 SELECT DISTINCT work_id,source_updated_at,author_offset
 FROM `singular-ally-404614.openalex_resolution_sept26_profiles_2014_2026_v1.multiple_orcid_holds`
)
SELECT r.work_id,r.source_updated_at,r.author_offset,r.slice_end,r.disposition,
 CASE
  WHEN p.profile_ref IS NOT NULL THEN p.profile_state
  WHEN c.work_id IS NOT NULL OR STARTS_WITH(r.disposition,'hold_') THEN 'held'
  ELSE 'unresolved'
 END AS profile_state,r.profile_ref
FROM released r LEFT JOIN `singular-ally-404614.openalex_resolution_sept26_profiles_2014_2026_v1.group_profiles` p
 ON r.profile_ref=p.profile_ref
 AND r.disposition IN ('proposed_orcid_name','matched_2025_orcid_name','matched_2026_orcid_name')
LEFT JOIN case_positions c ON r.work_id=c.work_id
 AND r.source_updated_at=c.source_updated_at AND r.author_offset=c.author_offset AND r.slice_end=2026
