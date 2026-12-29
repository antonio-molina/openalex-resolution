CREATE TEMP TABLE broader_extra_aff AS
SELECT t.w,COUNT(DISTINCT TO_JSON_STRING(ARRAY(
           SELECT AS STRUCT a.element.raw_affiliation_strings.list AS strings
           FROM UNNEST(r.authorships.list) a WITH OFFSET k ORDER BY k)))>1 AS version_guard
FROM broader_uncovered t JOIN `__RAW__` r
  ON r.id=CONCAT('https://openalex.org/W',CAST(t.w AS STRING))
GROUP BY t.w
