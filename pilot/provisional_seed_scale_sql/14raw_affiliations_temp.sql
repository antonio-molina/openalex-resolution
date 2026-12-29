CREATE TEMP TABLE scale_raw_affiliations AS
SELECT s.w,ARRAY(
 SELECT AS STRUCT ARRAY(
   SELECT REGEXP_REPLACE(x.element,r'[\w.+-]+@[\w.-]+','[email redacted]')
   FROM UNNEST(a.element.raw_affiliation_strings.list) x WITH OFFSET j
   WHERE x.element IS NOT NULL AND TRIM(x.element)!='' ORDER BY j
 ) AS raw FROM UNNEST(r.authorships.list) a WITH OFFSET k ORDER BY k
) AS affiliations
FROM `__SCOPE__` s JOIN `__RAW__` r
 ON r.id=CONCAT('https://openalex.org/W',CAST(s.w AS STRING)) AND r.updated_date=s.ts
