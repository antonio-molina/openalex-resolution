CREATE TEMP TABLE xhist_seeds AS
SELECT q.w,q.ts,
 ARRAY(SELECT COALESCE(a.element.author.id,'') FROM UNNEST(r.authorships.list) a WITH OFFSET k ORDER BY k) AS seeds
FROM (SELECT DISTINCT w,ts FROM xhist_positions) q
JOIN `__RAW__` r ON r.id=CONCAT('https://openalex.org/W',q.w) AND r.updated_date=q.ts
