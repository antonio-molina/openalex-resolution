CREATE TEMP TABLE repeated_author_positions_2026 AS
SELECT work_id, openalex_author_id, COUNT(*) AS author_occurrences,
       ARRAY_AGG(
           STRUCT(author_index, raw_author_name, raw_orcid)
           ORDER BY author_index LIMIT 20
       ) AS authorship_examples
FROM authorships_2026
WHERE author_index IS NOT NULL AND openalex_author_id IS NOT NULL
GROUP BY work_id, openalex_author_id
HAVING COUNT(*) > 1;
