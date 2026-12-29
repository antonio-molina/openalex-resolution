CREATE TEMP TABLE broader_extra_history AS
SELECT t.w,LOGICAL_OR(IFNULL(r.type='retraction' OR r.is_retracted,FALSE)) AS historical_sensitive,
       COUNT(DISTINCT TO_JSON_STRING(STRUCT(r.doi,r.type,r.publication_date,ARRAY(
           SELECT AS STRUCT a.element.raw_author_name AS name,a.element.raw_orcid AS account
           FROM UNNEST(r.authorships.list) a WITH OFFSET k ORDER BY k))))>1 AS version_guard,
       COUNTIF(r.updated_date=t.ts)=1 AS exact_current
FROM broader_uncovered t JOIN `__RAW__` r
  ON r.id=CONCAT('https://openalex.org/W',CAST(t.w AS STRING))
GROUP BY t.w
