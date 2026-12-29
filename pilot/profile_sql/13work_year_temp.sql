CREATE TEMP TABLE work_year AS
SELECT w.work_id,w.source_updated_at,w.slice_end,EXTRACT(YEAR FROM r.publication_date) AS publication_year,
 r.authors_count,LENGTH(w.dispositions) AS review_positions
FROM release_work w
LEFT JOIN `singular-ally-404614.openalex_sept26.works_raw` r
 ON r.id=w.work_id AND r.updated_date=w.source_updated_at
