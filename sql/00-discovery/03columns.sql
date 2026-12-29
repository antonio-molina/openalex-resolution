SELECT
    table_name, ordinal_position, column_name, data_type, is_nullable,
    is_partitioning_column, clustering_ordinal_position
FROM `singular-ally-404614.openalex_sept26.INFORMATION_SCHEMA.COLUMNS`
ORDER BY table_name, ordinal_position;
