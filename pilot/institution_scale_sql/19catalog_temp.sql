CREATE TEMP TABLE institution_catalog AS
WITH projected AS (
 SELECT REGEXP_EXTRACT(UPPER(id),r'(?:^|/)(I[0-9]+)$') AS id,
 REGEXP_EXTRACT(LOWER(ror),r'(0[0-9a-z]{6}[0-9]{2})/?$') AS ror,
 display_name,country_code,type,geo.city AS city,
 ARRAY(SELECT x.element FROM UNNEST(display_name_alternatives.list) x WHERE x.element IS NOT NULL) AS aliases,
 ARRAY(SELECT x.element FROM UNNEST(lineage.list) x WHERE x.element IS NOT NULL) AS lineage
 FROM `singular-ally-404614.openalex_sept26.institutions_raw`
), fingerprinted AS (
 SELECT *,TO_JSON_STRING(t) AS row_fingerprint FROM projected t WHERE id IS NOT NULL
)
SELECT * EXCEPT(row_fingerprint) FROM fingerprinted
QUALIFY ROW_NUMBER() OVER(PARTITION BY row_fingerprint)=1
