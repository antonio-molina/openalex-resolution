CREATE TEMP TABLE published_work AS
SELECT 2026 AS release_year,work_id,source_updated_at,dispositions,group_refs_hex
FROM `singular-ally-404614.openalex_resolution_sept26_2026_v1.work_versions`
UNION ALL
SELECT 2025,work_id,source_updated_at,dispositions,group_refs_hex
FROM `singular-ally-404614.openalex_resolution_sept26_2025_v1.work_versions`
