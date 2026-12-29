SELECT slice_end,work_id,source_updated_at FROM `__BASE__.work_versions`
UNION ALL
SELECT GREATEST(publication_year,2024) AS slice_end,work_id,source_updated_at
FROM `__DEST__.journal_priority_works`
