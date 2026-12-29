WITH ranked AS (
 SELECT id, COUNT(*) n, ARRAY_AGG(v ORDER BY ts DESC LIMIT 1)[OFFSET(0)] latest
 FROM versions v GROUP BY id
)
SELECT k.n,p.kind projected_type,k.latest.kind current_type,
 COUNT(*) ids,COUNTIF(p.ts<k.latest.ts) earlier,
 COUNTIF(p.src='journal' AND k.latest.src='repository') journal_to_repo,
 COUNTIF(p.src=k.latest.src AND p.sid=k.latest.sid) same_source
FROM projected p LEFT JOIN ranked k USING(id) LEFT JOIN versions v ON p.id=v.id AND p.ts=v.ts
WHERE v.id IS NULL
GROUP BY k.n,p.kind,k.latest.kind ORDER BY ids DESC,projected_type,current_type
