WITH keys AS (SELECT DISTINCT w,k,ts FROM review_positions)
SELECT r.id AS work_id,FORMAT_TIMESTAMP('%Y-%m-%dT%H:%M:%E6SZ',p.ts,'UTC') AS source_updated_at,p.k AS author_offset,
       r.authorships.list[SAFE_OFFSET(p.k)].element.raw_author_name AS raw_name,
       r.authorships.list[SAFE_OFFSET(p.k)].element.raw_orcid AS raw_orcid
FROM keys p JOIN `__RAW__` r ON r.id=CONCAT('https://openalex.org/W',CAST(p.w AS STRING)) AND r.updated_date=p.ts
