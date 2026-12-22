CREATE TEMP TABLE history AS
WITH raw AS (
 SELECT id,updated_date ts,publication_date pub,doi,type kind,is_retracted flag,
 primary_location.source.id venue,primary_location.source.type src,primary_topic.id topic,
 authors_count n,
 IFNULL(publication_date BETWEEN '2026-01-01' AND '2026-12-31' AND doi IS NOT NULL AND
 (type='retraction' OR (type IN ('article','review') AND primary_location.source.type!='repository' AND is_paratext IS FALSE)),FALSE) eligible
 FROM `singular-ally-404614.openalex_sept26.works_raw`
 WHERE id IN (SELECT id FROM keys_in_scope)
)
SELECT *,MAX(ts) OVER(PARTITION BY id) latest FROM raw
