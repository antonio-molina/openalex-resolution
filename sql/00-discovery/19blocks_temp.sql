CREATE TEMP TABLE name_block_stats_2026 AS
SELECT a.normalized_name,
       COUNT(*) AS authorships,
       COUNT(DISTINCT a.work_id) AS works,
       COUNT(DISTINCT a.openalex_author_id) AS openalex_profiles,
       COUNT(DISTINCT o.validated_orcid) AS distinct_valid_orcids
FROM authorships_2026 AS a
LEFT JOIN orcid_validation_2026 AS o ON a.raw_orcid = o.raw_orcid
WHERE a.normalized_name IS NOT NULL
  AND a.openalex_author_id IS NOT NULL
  AND a.author_index IS NOT NULL
GROUP BY a.normalized_name;
