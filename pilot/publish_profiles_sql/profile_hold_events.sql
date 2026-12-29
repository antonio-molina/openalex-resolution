SELECT h.published_ref AS profile_ref,2024 AS flagged_in_slice_end,TO_JSON_STRING(h) AS detail_json
FROM `singular-ally-404614.openalex_resolution_sept26_2014_2024_v1.anchor_review` h
UNION ALL
SELECT h.published_ref,2025,TO_JSON_STRING(h)
FROM `singular-ally-404614.openalex_resolution_sept26_2025_v1.anchor_review` h
