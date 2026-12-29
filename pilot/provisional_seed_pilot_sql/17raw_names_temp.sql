CREATE TEMP TABLE raw_names AS
SELECT s.w,ARRAY(
 SELECT AS STRUCT x.element.raw_author_name AS name,x.element.raw_orcid AS account
 FROM UNNEST(r.authorships.list) x WITH OFFSET k ORDER BY k
) AS authors
FROM sampled_works s JOIN `__RAW__` r
 ON r.id=CONCAT('https://openalex.org/W',CAST(s.w AS STRING)) AND r.updated_date=s.ts
