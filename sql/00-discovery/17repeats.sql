SELECT COUNT(*) AS repeated_author_work_pairs,
       COUNT(DISTINCT work_id) AS affected_works,
       COUNT(DISTINCT openalex_author_id) AS affected_profiles
FROM repeated_author_positions_2026;
