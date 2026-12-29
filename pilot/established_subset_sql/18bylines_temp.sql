CREATE TEMP TABLE broader_bylines AS
SELECT t.w,t.ts,s.doi,FALSE AS sensitive,s.y,
 ARRAY(SELECT AS STRUCT a.element.raw_author_name AS name,a.element.raw_orcid AS account
       FROM UNNEST(r.authorships.list) a WITH OFFSET k ORDER BY k) AS authors
FROM broader_work_keys t JOIN `__WORK_SCOPE__` s USING(w,ts)
JOIN `__RAW__` r
  ON r.id=CONCAT('https://openalex.org/W',CAST(t.w AS STRING)) AND r.updated_date=t.ts
