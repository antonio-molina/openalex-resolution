SELECT normalized_name, authorships, works, openalex_profiles, distinct_valid_orcids
FROM name_block_stats_2026
WHERE openalex_profiles > 1
ORDER BY openalex_profiles DESC, normalized_name
LIMIT 200;
