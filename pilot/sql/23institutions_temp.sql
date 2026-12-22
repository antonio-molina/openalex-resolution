CREATE TEMP TABLE mappings AS
SELECT id,updated_date ts,k,ARRAY(SELECT AS STRUCT i.element.id FROM UNNEST(a.element.institutions.list) i WITH OFFSET j ORDER BY j) institutions
FROM `singular-ally-404614.openalex_sept26.works_raw`
CROSS JOIN UNNEST(authorships.list) a WITH OFFSET k
WHERE id IN (SELECT id FROM focus)
