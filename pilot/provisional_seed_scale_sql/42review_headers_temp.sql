CREATE TEMP TABLE scale_review_headers AS
SELECT t.w,r.display_name AS title,r.publication_date
FROM (SELECT DISTINCT w,ts FROM scale_review_sources) t JOIN `__RAW__` r
 ON r.id=CONCAT('https://openalex.org/W',CAST(t.w AS STRING)) AND r.updated_date=t.ts
