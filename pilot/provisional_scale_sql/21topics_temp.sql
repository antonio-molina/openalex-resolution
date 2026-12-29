CREATE TEMP TABLE current_topics AS
SELECT s.w,REGEXP_EXTRACT(r.primary_topic.id,r'/T([0-9]+)$') AS topic
FROM current_works s JOIN `__RAW__` r
 ON r.id=CONCAT('https://openalex.org/W',CAST(s.w AS STRING)) AND r.updated_date=s.ts
WHERE r.primary_topic.id IS NOT NULL
