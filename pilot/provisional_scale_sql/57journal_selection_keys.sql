SELECT n.work_id,FORMAT_TIMESTAMP('%Y-%m-%dT%H:%M:%E6SZ',n.source_updated_at,'UTC') AS source_updated_at,
       n.authors_count,nw.y AS publication_year,nw.doi
FROM `__NEW_WORKS__` n JOIN current_works nw
 ON n.work_id=CONCAT('https://openalex.org/W',CAST(nw.w AS STRING)) AND n.source_updated_at=nw.ts
ORDER BY n.work_id
