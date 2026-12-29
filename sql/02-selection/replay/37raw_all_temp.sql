CREATE TEMP TABLE raw_all AS
SELECT id,updated_date ts,created_date created,primary_location.source.id sid,
 primary_location.source.type src,publication_year pub_year,
 doi,type kind,publication_date pub,is_retracted flag,is_paratext para,authors_count positions,
 EXISTS(SELECT 1 FROM UNNEST(locations.list) l WHERE l.element.source.type='repository') repo,
 EXISTS(SELECT 1 FROM UNNEST(locations.list) l WHERE l.element.source.type='journal') journal
FROM `singular-ally-404614.openalex_sept26.works_raw`
WHERE id IN (SELECT id FROM raw_scope)
