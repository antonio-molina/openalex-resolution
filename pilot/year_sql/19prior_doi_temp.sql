CREATE TEMP TABLE prior_doi AS
SELECT r.id,r.updated_date ts,r.doi
FROM `singular-ally-404614.openalex_sept26.works_raw` r
JOIN `singular-ally-404614.openalex_resolution_sept26_2026_v1.work_versions` w
 ON r.id=w.work_id AND r.updated_date=w.source_updated_at
