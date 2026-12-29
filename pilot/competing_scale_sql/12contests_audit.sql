SELECT COUNT(*) AS contests,COUNT(DISTINCT seed) AS seeds,COUNT(DISTINCT w) AS works,
       COUNTIF(ARRAY_LENGTH(candidates)>12) AS large_sets,MAX(ARRAY_LENGTH(candidates)) AS max_candidates,
       SUM(ARRAY_LENGTH(candidates)) AS candidate_links,
       SUM(ARRAY_LENGTH(candidates)*(ARRAY_LENGTH(candidates)-1)/2) AS pair_observations
FROM broader_contests
