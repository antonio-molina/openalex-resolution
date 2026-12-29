SELECT release_id,state,source_modified_ms,works,authorships,archive_sha256,
 proposed_groups AS new_groups,0 AS matched_groups,CAST(NULL AS STRING) AS anchor_archive_sha256
FROM `singular-ally-404614.openalex_resolution_sept26_2026_v1.release_manifest`
UNION ALL
SELECT release_id,state,source_modified_ms,works,authorships,archive_sha256,
 proposed_2025_groups,matched_2026_groups,anchor_archive_sha256
FROM `singular-ally-404614.openalex_resolution_sept26_2025_v1.release_manifest`
ORDER BY release_id
