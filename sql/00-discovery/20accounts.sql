WITH affiliation_evidence AS (
    SELECT
        a.normalized_name,
        TRIM(REGEXP_REPLACE(
            NORMALIZE_AND_CASEFOLD(raw_affiliation, NFKC),
            r'\s+', ' '
        )) AS normalized_affiliation,
        a.openalex_author_id, a.work_id, o.validated_orcid
    FROM authorships_2026 AS a
    JOIN orcid_validation_2026 AS o ON a.raw_orcid = o.raw_orcid
    CROSS JOIN UNNEST(a.raw_affiliations) AS raw_affiliation
    WHERE a.normalized_name IS NOT NULL
      AND o.validated_orcid IS NOT NULL
      AND a.author_index IS NOT NULL
)
SELECT COUNT(*) OVER() AS candidate_groups, normalized_name, normalized_affiliation,
       COUNT(DISTINCT work_id) AS works,
       COUNT(DISTINCT openalex_author_id) AS openalex_profiles,
       COUNT(DISTINCT validated_orcid) AS distinct_valid_orcids,
       ARRAY_AGG(DISTINCT validated_orcid ORDER BY validated_orcid LIMIT 20) AS orcids,
       ARRAY_AGG(DISTINCT openalex_author_id IGNORE NULLS
                 ORDER BY openalex_author_id LIMIT 20) AS author_ids
FROM affiliation_evidence
GROUP BY normalized_name, normalized_affiliation
HAVING COUNT(DISTINCT validated_orcid) > 1
ORDER BY distinct_valid_orcids DESC, works DESC, normalized_name, normalized_affiliation
LIMIT 200;
