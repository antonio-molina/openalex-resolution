SELECT EXTRACT(YEAR FROM publicationDate) AS y, type, is_retracted, COUNT(*) AS works
FROM `singular-ally-404614.openalex_sept26.works`
WHERE publicationDate BETWEEN '2014-01-01' AND '2026-12-31'
GROUP BY y,type,is_retracted ORDER BY y DESC,works DESC,type,is_retracted
