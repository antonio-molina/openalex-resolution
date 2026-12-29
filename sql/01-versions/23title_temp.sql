CREATE TEMP TABLE title_delta AS
WITH grouped AS (
 SELECT id,ARRAY_AGG(STRUCT(title AS txt) ORDER BY updated_date) v
 FROM `singular-ally-404614.openalex_sept26.works_raw`
 WHERE id IN (SELECT id FROM pairs) GROUP BY id
)
SELECT id,v[OFFSET(0)].txt IS DISTINCT FROM v[OFFSET(1)].txt AS title_changed,
 v[OFFSET(0)].txt IS NOT NULL AND v[OFFSET(1)].txt IS NULL AS title_lost
FROM grouped
