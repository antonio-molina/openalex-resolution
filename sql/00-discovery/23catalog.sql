WITH referenced AS (
    SELECT DISTINCT openalex_author_id
    FROM authorships_2026
    WHERE author_index IS NOT NULL AND openalex_author_id IS NOT NULL
),
catalog AS (
    SELECT id AS openalex_author_id, COUNT(*) AS catalog_rows
    FROM `singular-ally-404614.openalex_sept26.authors_raw`
    WHERE id IS NOT NULL
    GROUP BY openalex_author_id
)
SELECT COUNT(*) AS observed_original_profiles,
       COUNTIF(c.catalog_rows IS NULL) AS ids_missing_from_catalog,
       COUNTIF(c.catalog_rows > 1) AS ids_with_duplicate_catalog_entries
FROM referenced AS r
LEFT JOIN catalog AS c USING (openalex_author_id);
