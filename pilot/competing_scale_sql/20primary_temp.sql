CREATE TEMP TABLE broader_primary AS
SELECT t.w,r.primary_topic.id AS topic,r.primary_topic.display_name AS topic_name,
       r.primary_topic.subfield.id AS subfield
FROM broader_work_keys t JOIN `__RAW__` r
  ON r.id=CONCAT('https://openalex.org/W',CAST(t.w AS STRING)) AND r.updated_date=t.ts
