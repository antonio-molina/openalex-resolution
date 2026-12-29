CREATE TEMP TABLE group_evidence AS
WITH positions AS (
 SELECT m.*,EXTRACT(YEAR FROM r.publication_date) AS publication_year,
 r.authorships.list[SAFE_OFFSET(m.author_offset)].element AS author
 FROM group_members m
 JOIN `singular-ally-404614.openalex_sept26.works_raw` r
 ON r.id=m.work_id AND r.updated_date=m.source_updated_at
)
SELECT ref,work_id,slice_end,code,publication_year,author.raw_author_name AS raw_name,
 NULLIF(TRIM(REGEXP_REPLACE(NORMALIZE_AND_CASEFOLD(author.raw_author_name,NFKC),r'\s+',' ')),'') AS full_name,
 REGEXP_REPLACE(REGEXP_REPLACE(UPPER(TRIM(author.raw_orcid)),r'^HTTPS?://(WWW\.)?ORCID\.ORG/',''),r'[-\s]','') AS compact
FROM positions
