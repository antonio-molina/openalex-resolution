CREATE TEMP TABLE ef_review_raw_arrays AS
SELECT p.w,p.ts,
 ARRAY(SELECT AS STRUCT x.element.raw_author_name AS name,x.element.raw_orcid AS account
       FROM UNNEST(r.authorships.list) x WITH OFFSET k ORDER BY k) AS authors
FROM (SELECT DISTINCT w,ts FROM ef_report_keys) p JOIN `__RAW__` r
 ON r.id=CONCAT('https://openalex.org/W',p.w) AND r.updated_date=p.ts
