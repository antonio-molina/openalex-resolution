CREATE TEMP TABLE anchors AS
SELECT compact,block,published_ref,
 MAX(IF(code='P',release_year,NULL)) AS origin_year,
 COUNTIF(release_year=2025) AS members_2025,COUNTIF(release_year=2026) AS members_2026
FROM prior_accounts WHERE code IN ('P','X')
GROUP BY compact,block,published_ref
