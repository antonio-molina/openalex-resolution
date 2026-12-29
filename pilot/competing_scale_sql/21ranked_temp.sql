CREATE TEMP TABLE broader_ranked AS
SELECT t.w,ARRAY(
 SELECT AS STRUCT x.element.id,x.element.score FROM UNNEST(r.topics.list) x WITH OFFSET ordinal
 ORDER BY ordinal LIMIT 3
) AS alternate_topics
FROM broader_work_keys t JOIN `__RAW__` r
  ON r.id=CONCAT('https://openalex.org/W',CAST(t.w AS STRING)) AND r.updated_date=t.ts
