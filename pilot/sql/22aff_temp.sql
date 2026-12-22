CREATE TEMP TABLE strings AS
SELECT id,updated_date ts,k,a.element.raw_affiliation_strings.list affs
FROM `singular-ally-404614.openalex_sept26.works_raw`
CROSS JOIN UNNEST(authorships.list) a WITH OFFSET k
WHERE id IN (SELECT id FROM focus)
