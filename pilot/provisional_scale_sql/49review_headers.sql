SELECT p.case_id,p.profile_ref,p.role,raw.id AS work_id,
       FORMAT_TIMESTAMP('%Y-%m-%dT%H:%M:%E6SZ',p.ts,'UTC') AS source_updated_at,p.k AS author_offset,
       raw.display_name AS title,CAST(raw.publication_date AS STRING) AS publication_date,raw.doi,
       raw.primary_location.source.display_name AS venue
FROM review_positions p JOIN `__RAW__` raw ON raw.id=CONCAT('https://openalex.org/W',CAST(p.w AS STRING)) AND raw.updated_date=p.ts
ORDER BY case_id,profile_ref,role,publication_date DESC,work_id
