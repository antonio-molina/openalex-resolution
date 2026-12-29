CREATE TEMP TABLE projected AS
SELECT id,updatedDate ts,source.sourceId sid,source.sourceType src,doi,type kind,
 publicationDate pub,is_retracted flag,createdDate created,isParatext para
FROM `singular-ally-404614.openalex_sept26.works`
WHERE publicationDate BETWEEN '2026-01-01' AND '2026-12-31'
