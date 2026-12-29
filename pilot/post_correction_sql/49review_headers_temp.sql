CREATE TEMP TABLE corrected_review_headers AS
SELECT p.w,p.ts,r.display_name AS title,r.publication_date
FROM (SELECT DISTINCT w,ts FROM corrected_review_positions) p
JOIN `__RAW__` r ON r.id=CONCAT('https://openalex.org/W',CAST(p.w AS STRING)) AND r.updated_date=p.ts
