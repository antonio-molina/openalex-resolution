CREATE TEMP TABLE ef_review_works AS
SELECT p.w,p.ts,r.title,r.publication_date AS published,r.doi
FROM (SELECT DISTINCT w,ts FROM ef_report_keys) p JOIN `__RAW__` r
 ON r.id=CONCAT('https://openalex.org/W',p.w) AND r.updated_date=p.ts
