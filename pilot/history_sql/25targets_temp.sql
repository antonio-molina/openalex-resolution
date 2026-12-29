CREATE TEMP TABLE eligible_groups AS
WITH grouped AS (
 SELECT compact,block,COUNT(*) n,COUNT(DISTINCT id) works,COUNT(DISTINCT doi) dois
 FROM classified_account WHERE status='eligible_account' GROUP BY compact,block
)
SELECT g.*,a.published_ref,a.origin_year,a.members_2025,a.members_2026,
 CASE a.origin_year
 WHEN 2025 THEN 'matched_2025_orcid_name'
 WHEN 2026 THEN 'matched_2026_orcid_name'
 ELSE 'proposed_orcid_name' END AS status
FROM grouped g LEFT JOIN anchors a USING(compact,block)
WHERE g.n>1 OR a.published_ref IS NOT NULL
