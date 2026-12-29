CREATE TEMP TABLE ta_versions AS
SELECT p.w,r.updated_date AS ts,LOWER(TRIM(r.doi)) AS doi,
 ARRAY(SELECT AS STRUCT off AS k,x.element.raw_author_name AS raw_name,
  ARRAY_TO_STRING(REGEXP_EXTRACT_ALL(NORMALIZE_AND_CASEFOLD(x.element.raw_author_name,NFKC),r'[\p{L}]+'),' ') AS block
  FROM UNNEST(r.authorships.list) x WITH OFFSET off ORDER BY off) AS names
FROM (SELECT DISTINCT w FROM ta_panel WHERE abbreviated) p
JOIN `__RAW__` r ON r.id=CONCAT('https://openalex.org/W',p.w)
