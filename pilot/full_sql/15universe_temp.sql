CREATE TEMP TABLE universe AS
WITH expanded AS (
 SELECT id,ts,k,a.raw_name,a.raw_orcid,a.seed,
 NULLIF(TRIM(REGEXP_REPLACE(NORMALIZE_AND_CASEFOLD(a.raw_name,NFKC),r'\s+',' ')),'') block,
 REGEXP_REPLACE(REGEXP_REPLACE(UPPER(TRIM(a.raw_orcid)),r'^HTTPS?://(WWW\.)?ORCID\.ORG/',''),r'[-\s]','') compact
 FROM history JOIN byline USING(id,ts) CROSS JOIN UNNEST(authors) a WITH OFFSET k
 WHERE ts=latest AND eligible
)
SELECT *,COUNT(*) OVER(PARTITION BY block) frequency FROM expanded
