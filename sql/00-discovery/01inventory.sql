SELECT
    table_id,
    row_count,
    ROUND(size_bytes / POW(1024, 3), 2) AS size_gib,
    TIMESTAMP_MILLIS(last_modified_time) AS last_modified
FROM `singular-ally-404614.openalex_sept26.__TABLES__`
ORDER BY size_bytes DESC;
