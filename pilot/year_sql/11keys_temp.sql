CREATE TEMP TABLE keys_in_scope AS
SELECT DISTINCT id
FROM `singular-ally-404614.openalex_sept26.works_raw`
WHERE publication_date BETWEEN '2025-01-01' AND '2025-12-31'
  AND doi IS NOT NULL AND (type='retraction' OR
    (type IN ('article','review') AND primary_location.source.type!='repository' AND is_paratext IS FALSE))
