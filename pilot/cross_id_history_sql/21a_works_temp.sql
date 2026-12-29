CREATE TEMP TABLE xhist_works AS
SELECT q.w,q.ts,r.title,r.publication_date,r.primary_topic.id AS topic,
 r.primary_topic.subfield.id AS topic_family
FROM (SELECT DISTINCT w,ts FROM xhist_positions) q
JOIN `__RAW__` r ON r.id=CONCAT('https://openalex.org/W',q.w) AND r.updated_date=q.ts
