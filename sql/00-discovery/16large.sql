SELECT openalex_author_id, works, distinct_names, distinct_orcids,
       authorships_with_raw_name, authorships_with_raw_affiliation,
       name_examples, orcid_examples
FROM profile_stats_2026
ORDER BY works DESC, openalex_author_id
LIMIT 100;
