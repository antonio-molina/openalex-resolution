CREATE TEMP TABLE eligible AS
SELECT id work_id, COUNT(*) n, COUNT(DISTINCT publicationDate) dates,
 COUNT(DISTINCT type) types,COUNT(DISTINCT doi) dois,
 COUNT(DISTINCT is_retracted) flags, MIN(publicationDate) dt,
 COUNTIF(publicationDate>'2026-09-30') future_rows
FROM `singular-ally-404614.openalex_sept26.works`
WHERE publicationDate BETWEEN '2026-01-01' AND '2026-12-31'
GROUP BY id
