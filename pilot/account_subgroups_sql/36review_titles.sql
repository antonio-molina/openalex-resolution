SELECT c.w,c.ts,r.title,r.publication_date AS published
FROM (SELECT DISTINCT w,ts FROM indexed_review_members) c
JOIN `__RAW__` r ON r.id=CONCAT('https://openalex.org/W',CAST(c.w AS STRING)) AND r.updated_date=c.ts
ORDER BY c.w,c.ts
