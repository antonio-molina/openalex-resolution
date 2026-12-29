SELECT table_name, partition_id, total_rows, total_logical_bytes, last_modified_time
FROM `singular-ally-404614.openalex_sept26.INFORMATION_SCHEMA.PARTITIONS`
ORDER BY table_name, partition_id;
