CREATE TEMP TABLE current_works AS
SELECT w,ts,y,doi,n FROM `__WORK_SCOPE__`
UNION ALL
SELECT CAST(REGEXP_EXTRACT(n.work_id,r'/W([0-9]+)$') AS INT64),n.source_updated_at,
       EXTRACT(YEAR FROM r.publication_date),r.doi,n.authors_count
FROM `__NEW_WORKS__` n JOIN `__RAW__` r ON r.id=n.work_id AND r.updated_date=n.source_updated_at
