CREATE TEMP TABLE headers AS
SELECT t.w,r.display_name AS title,r.publication_date
FROM sampled_works t JOIN `__RAW__` r
  ON r.id=CONCAT('https://openalex.org/W',CAST(t.w AS STRING)) AND r.updated_date=t.ts
