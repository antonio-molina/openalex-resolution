SELECT work_id, openalex_author_id, author_occurrences, authorship_examples
FROM repeated_author_positions_2026
ORDER BY author_occurrences DESC, work_id, openalex_author_id
LIMIT 200;
