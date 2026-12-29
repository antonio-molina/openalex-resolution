CREATE TEMP TABLE anchors AS
SELECT compact,block,published_ref,COUNT(*) n_2026,COUNT(DISTINCT seed) seeds_2026
FROM prior_accounts WHERE code='P'
GROUP BY compact,block,published_ref
