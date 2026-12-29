WITH catalog AS (
 SELECT id,ANY_VALUE(display_name) display_name
 FROM `singular-ally-404614.openalex_sept26.authors_raw`
 GROUP BY id HAVING COUNT(*)=1
), compared AS (
 SELECT work_id,author_index,raw_author_name,display_name,
 normalized_name=NULLIF(TRIM(REGEXP_REPLACE(NORMALIZE_AND_CASEFOLD(display_name,NFKC),r'\s+',' ')),'') same
 FROM authorships_2026 JOIN catalog ON openalex_author_id=id
 WHERE author_index IS NOT NULL
)
SELECT COUNT(*) unique_catalog_occurrences,COUNTIF(same) matches,COUNTIF(NOT same) different,
 COUNTIF(same IS NULL) missing,
 ARRAY_AGG(IF(NOT same,STRUCT(work_id,author_index,raw_author_name,display_name),NULL) IGNORE NULLS ORDER BY FARM_FINGERPRINT(work_id),author_index LIMIT 25) examples
FROM compared
