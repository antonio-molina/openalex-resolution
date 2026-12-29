CREATE TEMP TABLE informative_affiliations AS
WITH occurrences AS (
 SELECT s.w,k,ordinal,REGEXP_REPLACE(NORMALIZE_AND_CASEFOLD(x.element,NFKC),r'[\w.+-]+@[\w.-]+','') AS raw
 FROM current_works s JOIN current_topics t USING(w) JOIN `__RAW__` r
 ON r.id=CONCAT('https://openalex.org/W',CAST(s.w AS STRING)) AND r.updated_date=s.ts
 CROSS JOIN UNNEST(r.authorships.list) a WITH OFFSET k
 CROSS JOIN UNNEST(a.element.raw_affiliation_strings.list) x WITH OFFSET ordinal
 WHERE x.element IS NOT NULL
), keys AS (
 SELECT w,k,ordinal,SHA256(ARRAY_TO_STRING(REGEXP_EXTRACT_ALL(raw,r'[\p{L}\p{N}]+'),' ')) AS affiliation_key
 FROM occurrences WHERE ARRAY_LENGTH(REGEXP_EXTRACT_ALL(raw,r'[\p{L}\p{Nl}\p{No}]+'))>=4
)
SELECT w,k,affiliation_key,MIN(ordinal) AS affiliation_offset FROM keys GROUP BY w,k,affiliation_key
