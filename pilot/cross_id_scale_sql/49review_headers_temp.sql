CREATE TEMP TABLE xid_review_headers AS
SELECT q.w,q.ts,r.title,r.publication_date,r.primary_location.source.display_name AS venue,
 NULLIF(r.doi,'') AS doi
FROM (SELECT DISTINCT p.w,h.ts FROM xid_review_positions p JOIN xid_headers h USING(w)) q
JOIN `__RAW__` r ON r.id=CONCAT('https://openalex.org/W',q.w) AND r.updated_date=q.ts
