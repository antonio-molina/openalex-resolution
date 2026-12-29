CREATE TEMP TABLE release_work AS
SELECT 2024 AS slice_end,work_id,source_updated_at,dispositions,group_refs_hex
FROM `singular-ally-404614.openalex_resolution_sept26_2014_2024_v1.work_versions`
UNION ALL
SELECT 2025,work_id,source_updated_at,dispositions,group_refs_hex
FROM `singular-ally-404614.openalex_resolution_sept26_2025_v1.work_versions`
UNION ALL
SELECT 2026,work_id,source_updated_at,dispositions,group_refs_hex
FROM `singular-ally-404614.openalex_resolution_sept26_2026_v1.work_versions`
