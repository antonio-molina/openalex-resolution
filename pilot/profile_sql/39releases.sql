SELECT 2024 AS slice_end,release_id,state,source_modified_ms,works,authorships,archive_sha256,
 proposed_historical_groups AS new_groups,anchor_2025_archive_sha256 AS pin_2025,
 anchor_2026_archive_sha256 AS pin_2026
FROM `singular-ally-404614.openalex_resolution_sept26_2014_2024_v1.release_manifest`
UNION ALL
SELECT 2025,release_id,state,source_modified_ms,works,authorships,archive_sha256,
 proposed_2025_groups,NULL,anchor_archive_sha256
FROM `singular-ally-404614.openalex_resolution_sept26_2025_v1.release_manifest`
UNION ALL
SELECT 2026,release_id,state,source_modified_ms,works,authorships,archive_sha256,
 proposed_groups,NULL,NULL
FROM `singular-ally-404614.openalex_resolution_sept26_2026_v1.release_manifest`
ORDER BY slice_end
