SELECT slice_end,work_id,source_updated_at,dispositions,group_refs_hex FROM `__BASE__.work_versions`
UNION ALL
SELECT slice_end,work_id,source_updated_at,REPEAT('T',authors_count),''
FROM `__DEST__.doi_only_works`
