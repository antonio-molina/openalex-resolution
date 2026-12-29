CREATE TEMP TABLE prior_doi AS
SELECT r.id,r.updated_date ts,r.doi
FROM `singular-ally-404614.openalex_sept26.works_raw` r
JOIN published_work w
 ON r.id=w.work_id AND r.updated_date=w.source_updated_at
