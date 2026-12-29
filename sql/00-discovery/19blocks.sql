SELECT COUNT(*) AS name_blocks,
       SUM(DIV(authorships*(authorships-1),2)) naive_pairs,
       SUM(IF(authorships>100,DIV(authorships*(authorships-1),2),0)) large_pairs,
       SUM(IF(authorships>100,authorships,0)) large_rows,
       COUNTIF(openalex_profiles > 1) AS names_with_multiple_profiles,
       COUNTIF(authorships > 100) AS blocks_over_100_authorships,
       COUNTIF(authorships > 1000) AS blocks_over_1000_authorships,
       COUNTIF(authorships > 10000) AS blocks_over_10000_authorships,
       APPROX_QUANTILES(authorships, 100)[SAFE_OFFSET(95)] AS p95_authorships,
       APPROX_QUANTILES(authorships, 100)[SAFE_OFFSET(99)] AS p99_authorships,
       MAX(authorships) AS max_authorships
FROM name_block_stats_2026;
