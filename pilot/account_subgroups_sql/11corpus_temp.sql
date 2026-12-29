CREATE TEMP TABLE indexed_corpus AS
SELECT c.* REPLACE(COALESCE(r.target,c.ref) AS ref,COALESCE(r.target_state,c.state) AS state)
FROM `__CORPUS__` c LEFT JOIN `__BASE__.account_merge_routes` r ON r.source=c.ref
