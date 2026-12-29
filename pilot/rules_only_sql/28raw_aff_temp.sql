CREATE TEMP TABLE rule_raw_aff AS
WITH source AS (
 SELECT k.w,k.k,x.element AS raw
 FROM rule_needed k JOIN `singular-ally-404614.openalex_sept26.works_raw` r
  ON r.id=CONCAT('https://openalex.org/W',CAST(k.w AS STRING)) AND r.updated_date=k.ts
 CROSS JOIN UNNEST(r.authorships.list) a WITH OFFSET off
 CROSS JOIN UNNEST(a.element.raw_affiliation_strings.list) x
 WHERE k.k=off AND x.element IS NOT NULL
), tokens AS (
 SELECT w,k, REGEXP_EXTRACT_ALL(REGEXP_REPLACE(NORMALIZE_AND_CASEFOLD(raw,NFKC),
  r'[\w.+-]+@[\w.-]+',''),r'[\p{L}\p{Nl}\p{No}]+') AS parts FROM source
)
SELECT w,k,ARRAY_AGG(DISTINCT SHA256(ARRAY_TO_STRING(parts,' '))) AS affs
FROM tokens WHERE ARRAY_LENGTH(parts)>=4 GROUP BY w,k
