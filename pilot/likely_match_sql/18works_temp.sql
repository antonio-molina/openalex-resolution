CREATE TEMP TABLE likely_works AS
SELECT p.w,p.ts,r.title,r.publication_year AS year,r.publication_date AS published,
 r.primary_topic.id AS topic,r.primary_topic.subfield.id AS subfield,r.is_retracted AS retracted
FROM (SELECT DISTINCT w,ts FROM likely_keys) p JOIN `__RAW__` r
 ON r.id=CONCAT('https://openalex.org/W',p.w) AND r.updated_date=p.ts
