CREATE TEMP TABLE provisional_delta AS
SELECT * FROM orcid_cluster_keys
UNION ALL SELECT * FROM context_cluster_keys
