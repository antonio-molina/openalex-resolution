CREATE TEMP TABLE bp_seen AS
WITH endpoints AS (
 SELECT a AS ref FROM `__OLD_EDGES__` UNION DISTINCT SELECT b FROM `__OLD_EDGES__`
)
SELECT DISTINCT COALESCE(m.target,e.ref) AS ref
FROM endpoints e LEFT JOIN `__MAP__` m ON m.source=e.ref
