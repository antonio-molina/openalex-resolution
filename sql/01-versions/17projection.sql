WITH audit AS (
 SELECT p.id,p.src,p.ts,v.id IS NOT NULL matched,
 p.sid IS DISTINCT FROM v.sid OR p.src IS DISTINCT FROM v.src source_diff,
 p.doi IS DISTINCT FROM v.doi OR p.kind IS DISTINCT FROM v.kind
 OR p.pub IS DISTINCT FROM v.pub OR p.flag IS DISTINCT FROM v.flag
 OR p.created IS DISTINCT FROM v.created OR p.para IS DISTINCT FROM v.para other_diff,
 CASE WHEN d.id IS NOT NULL THEN 'double' WHEN k.id IS NOT NULL THEN 'single' ELSE 'absent' END bucket,
 CASE WHEN d.id IS NULL THEN NULL WHEN p.ts=d.newer.ts THEN 'newer' WHEN p.ts=d.older.ts THEN 'older' ELSE 'neither' END generation
 FROM projected p LEFT JOIN versions v USING(id,ts)
 LEFT JOIN pairs d USING(id) LEFT JOIN (SELECT DISTINCT id FROM versions) k USING(id)
)
SELECT bucket,generation,COUNT(*) projected_rows,COUNTIF(matched) matched_version,
 COUNTIF(matched AND source_diff) source_changes,COUNTIF(matched AND other_diff) other_changes,
 COUNTIF(src='repository') repository, COUNTIF(src='journal') journal,
 MIN(ts) earliest,MAX(ts) latest
FROM audit GROUP BY bucket,generation ORDER BY bucket,generation
