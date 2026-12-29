WITH keys AS (SELECT DISTINCT w,k,ts FROM review_positions)
SELECT r.id AS work_id,FORMAT_TIMESTAMP('%Y-%m-%dT%H:%M:%E6SZ',p.ts,'UTC') AS source_updated_at,p.k AS author_offset,
       ARRAY(SELECT REGEXP_REPLACE(x.element,r'[\w.+-]+@[\w.-]+','[email redacted]')
             FROM UNNEST(r.authorships.list[SAFE_OFFSET(p.k)].element.raw_affiliation_strings.list) x
             WITH OFFSET k WHERE x.element IS NOT NULL ORDER BY k) AS affiliations
FROM keys p JOIN `__RAW__` r ON r.id=CONCAT('https://openalex.org/W',CAST(p.w AS STRING)) AND r.updated_date=p.ts
