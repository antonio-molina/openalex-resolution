CREATE TEMP TABLE profile_stats_2026 AS
SELECT
    a.openalex_author_id,
    COUNT(*) AS authorships,
    COUNTIF(NULLIF(TRIM(a.raw_orcid),'') IS NOT NULL) AS raw_present,
    COUNT(DISTINCT a.work_id) AS works,
    COUNT(DISTINCT a.normalized_name) AS distinct_names,
    COUNT(DISTINCT o.validated_orcid) AS distinct_orcids,
    COUNTIF(o.validated_orcid IS NOT NULL) AS authorships_with_valid_orcid,
    COUNTIF(a.normalized_name IS NOT NULL) AS authorships_with_raw_name,
    COUNTIF(ARRAY_LENGTH(a.raw_affiliations) > 0) AS authorships_with_raw_affiliation,
    ARRAY_AGG(DISTINCT a.normalized_name IGNORE NULLS
              ORDER BY a.normalized_name LIMIT 20) AS name_examples,
    ARRAY_AGG(DISTINCT o.validated_orcid IGNORE NULLS
              ORDER BY o.validated_orcid LIMIT 20) AS orcid_examples
FROM authorships_2026 AS a
LEFT JOIN orcid_validation_2026 AS o ON a.raw_orcid = o.raw_orcid
WHERE a.author_index IS NOT NULL AND a.openalex_author_id IS NOT NULL
GROUP BY a.openalex_author_id;
