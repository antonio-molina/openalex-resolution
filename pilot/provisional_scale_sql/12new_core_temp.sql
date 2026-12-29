CREATE TEMP TABLE new_core AS
SELECT CAST(REGEXP_EXTRACT(n.work_id,r'/W([0-9]+)$') AS INT64) AS w,n.source_updated_at AS ts,k,
       IFNULL(SAFE_CAST(REGEXP_EXTRACT(a.element.author.id,r'/A([0-9]+)$') AS INT64),0) AS seed,
       NULLIF(TRIM(REGEXP_REPLACE(NORMALIZE_AND_CASEFOLD(a.element.raw_author_name,NFKC),r'\s+',' ')),'') AS block,
       NULLIF(REGEXP_REPLACE(REGEXP_REPLACE(UPPER(TRIM(a.element.raw_orcid)),r'^HTTPS?://(WWW\.)?ORCID\.ORG/',''),r'[-\s]',''),'') AS compact
FROM `__NEW_WORKS__` n JOIN `__RAW__` r ON r.id=n.work_id AND r.updated_date=n.source_updated_at
CROSS JOIN UNNEST(r.authorships.list) a WITH OFFSET k
