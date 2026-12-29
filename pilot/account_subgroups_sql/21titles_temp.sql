CREATE TEMP TABLE indexed_titles AS
WITH version_titles AS (
 SELECT e.w,e.ts,r.publication_date AS published,
   REGEXP_EXTRACT_ALL(NORMALIZE_AND_CASEFOLD(COALESCE(r.title,''),NFKC),r'[\p{L}]+') AS title_tokens
 FROM (SELECT DISTINCT w,ts FROM indexed_positions) e
 JOIN `__RAW__` r ON r.id=CONCAT('https://openalex.org/W',CAST(e.w AS STRING)) AND r.updated_date=e.ts
)
SELECT w,ts,published,IF(ARRAY_LENGTH(title_tokens)>=5,TO_HEX(SHA256(ARRAY_TO_STRING(title_tokens,' '))),NULL) AS title_key
FROM version_titles
