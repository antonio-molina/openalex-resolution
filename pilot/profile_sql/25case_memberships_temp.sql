CREATE TEMP TABLE case_memberships AS
SELECT h.case_id,h.side,m.ref
FROM `singular-ally-404614.openalex_resolution_sept26_2026_v1.multiple_orcid_holds` h
JOIN group_members m ON h.work_id=m.work_id AND h.source_updated_at=m.source_updated_at
 AND h.author_offset=m.author_offset AND m.slice_end=2026
