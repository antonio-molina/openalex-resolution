SELECT validated_orcid, authorships, works, openalex_profile_count,
       distinct_names, openalex_author_ids, name_examples
FROM orcid_profile_stats_2026
WHERE openalex_profile_count > 1
ORDER BY openalex_profile_count DESC, works DESC, validated_orcid
LIMIT 200;
