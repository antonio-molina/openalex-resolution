CREATE TEMP TABLE scale_raw_names AS
SELECT s.w,ARRAY(
 SELECT IFNULL(x.element.raw_author_name,'') FROM UNNEST(r.authorships.list) x WITH OFFSET k ORDER BY k
) AS names
FROM `__SCOPE__` s JOIN `__RAW__` r
 ON r.id=CONCAT('https://openalex.org/W',CAST(s.w AS STRING)) AND r.updated_date=s.ts
