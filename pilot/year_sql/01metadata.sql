SELECT table_id, row_count, size_bytes, last_modified_time
FROM `singular-ally-404614.openalex_sept26.__TABLES__`
WHERE table_id IN ('works_raw','institutions_raw') ORDER BY table_id
