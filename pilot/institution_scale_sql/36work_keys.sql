SELECT COUNT(*) AS works,
 COUNTIF(work_id IS DISTINCT FROM CONCAT('https://openalex.org/W',
 CAST(SAFE_CAST(REGEXP_EXTRACT(work_id,r'/W([0-9]+)$') AS INT64) AS STRING))) AS errors
FROM `singular-ally-404614.openalex_resolution_sept26_profiles_2014_2026_v1.work_versions`
