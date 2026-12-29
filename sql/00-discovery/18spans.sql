SELECT COUNT(*) AS total_valid_orcids_with_resolved_profiles,
       COUNTIF(openalex_profile_count = 1) AS orcids_with_one_profile,
       COUNTIF(openalex_profile_count > 1) AS orcids_with_multiple_profiles,
       COUNTIF(openalex_profile_count > 2) AS orcids_with_more_than_two_profiles,
       MAX(openalex_profile_count) AS max_profiles_per_orcid,
       ROUND(100 * SAFE_DIVIDE(COUNTIF(openalex_profile_count > 1), COUNT(*)), 2)
           AS orcid_fragmentation_indicator_pct
FROM orcid_profile_stats_2026;
