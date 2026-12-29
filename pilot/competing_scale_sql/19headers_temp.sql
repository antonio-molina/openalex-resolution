CREATE TEMP TABLE broader_headers AS
SELECT t.w,r.display_name AS title,r.publication_date
FROM broader_work_keys t JOIN `__RAW__` r
  ON r.id=CONCAT('https://openalex.org/W',CAST(t.w AS STRING)) AND r.updated_date=t.ts
