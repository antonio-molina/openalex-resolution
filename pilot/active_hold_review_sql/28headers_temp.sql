CREATE TEMP TABLE hold_review_headers AS
SELECT k.w,k.ts,r.display_name AS title,r.publication_date
FROM (SELECT DISTINCT w,ts FROM hold_review_work_keys) k JOIN `__RAW__` r
 ON r.id=CONCAT('https://openalex.org/W',CAST(k.w AS STRING)) AND r.updated_date=k.ts
