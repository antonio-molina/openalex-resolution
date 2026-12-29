CREATE TEMP TABLE ct_review_papers AS
SELECT p.w,p.ts,r.title,r.doi FROM (SELECT DISTINCT w,ts FROM ct_review_positions) p
JOIN `__RAW__` r ON r.id=CONCAT('https://openalex.org/W',p.w) AND r.updated_date=p.ts
