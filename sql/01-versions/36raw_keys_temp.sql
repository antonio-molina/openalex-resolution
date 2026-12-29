CREATE TEMP TABLE raw_scope AS
SELECT id,COUNT(*) n,COUNTIF(publication_year IS DISTINCT FROM 2026) year_diff
FROM `singular-ally-404614.openalex_sept26.works_raw`
WHERE publication_date BETWEEN '2026-01-01' AND '2026-12-31'
GROUP BY id
