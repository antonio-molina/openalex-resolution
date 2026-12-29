SELECT openalex_author_id, works, authorships, distinct_names, distinct_orcids,
       authorships_with_valid_orcid, name_examples, orcid_examples
FROM profile_stats_2026
WHERE distinct_orcids > 1
ORDER BY distinct_orcids DESC, distinct_names DESC, works DESC, openalex_author_id
LIMIT 200;
