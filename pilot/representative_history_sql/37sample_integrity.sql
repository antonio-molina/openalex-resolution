SELECT (SELECT COUNT(*) FROM representative_sample) AS sampled_positions,
 (SELECT COUNT(*) FROM rule_needed) AS required_positions,
 (SELECT COUNT(*) FROM sampled_details) AS extracted_positions,
 (SELECT COUNT(DISTINCT TO_JSON_STRING(STRUCT(w,k))) FROM sampled_details) AS distinct_details,
 (SELECT COUNT(*) FROM sampled_histories WHERE w=peer_work OR target_doi=peer_doi) AS departure_count,
 (SELECT SUM(n) FROM (SELECT ANY_VALUE(population) AS n FROM representative_sample GROUP BY era,has_orcid,lifecycle)) AS covered_population
