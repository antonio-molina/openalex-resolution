CREATE TEMP TABLE raw_keys AS
SELECT w.id work_id,COUNT(*) m, COUNT(DISTINCT publication_date) dates,
 COUNTIF(publication_date IS DISTINCT FROM dt) different_date,
 COUNTIF(publication_year IS DISTINCT FROM 2026) other_year,
 COUNT(DISTINCT authors_count) sizes,MIN(authors_count) min_size,MAX(authors_count) max_size
FROM `singular-ally-404614.openalex_sept26.works_raw` w JOIN eligible e ON w.id=e.work_id
GROUP BY w.id
