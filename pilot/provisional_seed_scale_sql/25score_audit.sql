SELECT COUNT(*) AS seeds,SUM(positions) AS positions,SUM(CAST(outcome.cluster_count AS INT64)) AS clusters,
 SUM(CAST(outcome.participants AS INT64)) AS promoted,
 SUM(CAST(outcome.moved AS INT64)) AS moved_excluding_survivors,
 SUM(ARRAY_LENGTH(outcome.redirects)) AS combined_fragments,
 COUNTIF(ARRAY_LENGTH(outcome.redirects)>0) AS seeds_with_merge
FROM scale_scored
