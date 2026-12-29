CREATE TEMP TABLE eligible_groups AS
WITH grouped AS (
 SELECT compact,block,COUNT(*) n,COUNT(DISTINCT id) works,COUNT(DISTINCT doi) dois,
 COUNT(DISTINCT seed) distinct_seeds,COUNTIF(seed IS NULL) missing_seeds
 FROM classified_account WHERE status='eligible_account' GROUP BY compact,block
)
SELECT g.*,a.published_ref,IFNULL(a.n_2026,0) n_2026,
 IF(a.published_ref IS NULL,'proposed_orcid_name','matched_2026_orcid_name') AS status
FROM grouped g LEFT JOIN anchors a USING(compact,block)
WHERE g.n>1 OR a.published_ref IS NOT NULL
