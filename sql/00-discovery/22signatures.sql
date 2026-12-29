SELECT COUNT(*) AS authorship_affiliation_signature_occurrences,
       APPROX_COUNT_DISTINCT(raw_affiliation) AS approx_unique_raw_affiliations,
       APPROX_COUNT_DISTINCT(
           TRIM(REGEXP_REPLACE(
               NORMALIZE_AND_CASEFOLD(raw_affiliation, NFKC), r'\s+', ' '
           ))
       ) AS approx_unique_normalized_affiliations
FROM authorships_2026 AS a
CROSS JOIN UNNEST(a.raw_affiliations) AS raw_affiliation
WHERE a.author_index IS NOT NULL;
