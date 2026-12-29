CREATE TEMP TABLE ar_venue_history AS
SELECT w.w,w.ts,r.primary_location.source.id AS journal,w.subfield,w.year
FROM `__WORKS__` w JOIN `__RAW__` r
 ON r.id=CONCAT('https://openalex.org/W',w.w) AND r.updated_date=w.ts
WHERE r.primary_location.source.type='journal' AND r.primary_location.source.id IS NOT NULL
