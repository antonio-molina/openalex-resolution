SELECT  job_id,job_type,creation_time,end_time, destination_table.table_id target,statement_type
FROM `singular-ally-404614.region-europe-west2.INFORMATION_SCHEMA.JOBS_BY_PROJECT`
WHERE creation_time BETWEEN TIMESTAMP '2026-09-20' AND TIMESTAMP '2026-10-08'
 AND destination_table.project_id='singular-ally-404614' AND destination_table.dataset_id='openalex_sept26'
 AND destination_table.table_id IN ('works_raw','works') AND state='DONE' AND error_result IS NULL
ORDER BY creation_time
