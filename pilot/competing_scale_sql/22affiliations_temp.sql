CREATE TEMP TABLE broader_affiliations AS
SELECT t.w,ARRAY(
 SELECT AS STRUCT ARRAY(
   SELECT REGEXP_REPLACE(x.element,r'[\w.+-]+@[\w.-]+','[email redacted]')
   FROM UNNEST(a.element.raw_affiliation_strings.list) x WITH OFFSET i
   WHERE x.element IS NOT NULL AND TRIM(x.element)!='' ORDER BY i
 ) AS raw FROM UNNEST(r.authorships.list) a WITH OFFSET k ORDER BY k
) AS affiliations
FROM broader_work_keys t JOIN `__RAW__` r
  ON r.id=CONCAT('https://openalex.org/W',CAST(t.w AS STRING)) AND r.updated_date=t.ts
