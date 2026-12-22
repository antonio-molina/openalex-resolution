WITH counts AS (
 SELECT id,ts,COUNT(*) n,COUNT(DISTINCT k) offsets FROM strings GROUP BY id,ts
), inst AS (
 SELECT id,ts,COUNT(*) n,COUNT(DISTINCT k) offsets FROM mappings GROUP BY id,ts
)
SELECT COUNT(*) AS version_count,COUNTIF(h.ts!=latest) AS earlier_versions,
 COUNTIF(h.ts!=latest AND h.n>100) AS earlier_pointer_only,
 COUNTIF(IFNULL(c.n,0)!=h.n OR IFNULL(c.offsets,0)!=h.n OR IFNULL(m.n,0)!=h.n OR IFNULL(m.offsets,0)!=h.n) AS errors,
 (SELECT COUNT(*) FROM focus) AS expected,
 (SELECT COUNT(*) FROM chosen_blocks) AS blocks
FROM history h LEFT JOIN counts c USING(id,ts) LEFT JOIN inst m USING(id,ts)
WHERE h.id IN (SELECT id FROM focus)
