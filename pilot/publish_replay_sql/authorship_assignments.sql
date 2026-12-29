SELECT work_id,source_updated_at,author_offset,slice_end,disposition,profile_state,profile_ref
FROM `__BASE__.authorship_assignments`
UNION ALL
SELECT w.work_id,w.source_updated_at,a.author_offset,w.slice_end,a.disposition,'held',a.profile_ref
FROM `__DEST__.doi_only_authorships` a JOIN `__DEST__.doi_only_works` w USING(work_id)
