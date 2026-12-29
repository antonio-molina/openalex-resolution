CREATE TEMP TABLE journal_priority_new_works AS
__VERSION_SELECTION__
SELECT c.id AS work_id,c.v.updated_date AS source_updated_at,c.v.authors_count
FROM choice c
LEFT JOIN `__BASE__.work_versions` p ON p.work_id=c.id
WHERE p.work_id IS NULL AND NOT c.ambiguous AND c.v.eligible
  AND c.v.publication_date BETWEEN DATE '2014-01-01' AND DATE '2026-12-31'
