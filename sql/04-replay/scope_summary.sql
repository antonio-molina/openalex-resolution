SELECT status, eligibility_branch,
       IF(status = 'eligible_latest_missing_from_release', SUBSTR(TO_HEX(SHA256(work_id)), 1, 2), NULL) AS shard,
       COUNT(*) AS works,
       SUM(latest_version.authors_count) AS authorships,
       SUM(IFNULL(released_rows, 0)) AS prior_release_rows,
       SUM(IFNULL(released_positions, 0)) AS prior_release_positions,
       ARRAY_AGG(IF(status = 'eligible_latest_missing_from_release',
         STRUCT(work_id, FORMAT_TIMESTAMP('%Y-%m-%dT%H:%M:%E6SZ', latest_version.updated_date, 'UTC') AS ts,
           latest_version.publication_date AS published,
           latest_version.authors_count AS authors_count, latest_version.type AS work_type,
           latest_version.source_type AS source_type, latest_version.is_paratext AS is_paratext),
         NULL) IGNORE NULLS ORDER BY work_id) AS new_works
FROM classified
GROUP BY status, eligibility_branch, shard
ORDER BY status, eligibility_branch, shard
