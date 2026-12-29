CREATE TEMP TABLE orcid_profile_stats_2026 AS
SELECT
    o.validated_orcid,
    COUNT(*) AS authorships,
    COUNTIF(NULLIF(TRIM(a.raw_orcid),'') IS NOT NULL) AS raw_present,
    COUNT(DISTINCT a.work_id) AS works,
    COUNT(DISTINCT a.openalex_author_id) AS openalex_profile_count,
    COUNT(DISTINCT a.normalized_name) AS distinct_names,
    ARRAY_AGG(DISTINCT a.openalex_author_id IGNORE NULLS
              ORDER BY a.openalex_author_id LIMIT 20) AS openalex_author_ids,
    ARRAY_AGG(DISTINCT a.normalized_name IGNORE NULLS
              ORDER BY a.normalized_name LIMIT 20) AS name_examples
FROM authorships_2026 AS a
JOIN orcid_validation_2026 AS o ON a.raw_orcid = o.raw_orcid
WHERE o.validated_orcid IS NOT NULL
  AND a.openalex_author_id IS NOT NULL
  AND a.author_index IS NOT NULL
GROUP BY o.validated_orcid;
