WITH s AS (
 SELECT p.id,p.ts AS projected_ts,v.ts AS raw_ts,p.pub IS DISTINCT FROM v.pub date_diff,
 p.doi IS DISTINCT FROM v.doi doi_diff,p.sid IS DISTINCT FROM v.sid source_diff,
 p.kind IS DISTINCT FROM v.kind type_diff,p.flag IS DISTINCT FROM v.flag flag_diff,
 p.kind='retraction' OR v.kind='retraction' OR p.flag OR v.flag sensitive,
 IFNULL((v.kind IN ('article','review') AND v.src!='repository' AND v.para IS FALSE OR v.kind='retraction')
  AND v.doi IS NOT NULL AND EXTRACT(YEAR FROM v.pub)=2026,FALSE) direct,
 v.kind, v.src
 FROM projected p JOIN versions v USING(id)
 WHERE p.id NOT IN (SELECT id FROM pairs)
)
SELECT CASE WHEN projected_ts=raw_ts THEN 'same' WHEN projected_ts<raw_ts THEN 'projected_older' ELSE 'projected_newer' END link,
 date_diff,direct,COUNT(*) ids,COUNTIF(doi_diff) doi_changes,COUNTIF(source_diff) source_changes,
 COUNTIF(type_diff) type_changes,COUNTIF(flag_diff) flag_changes,COUNTIF(sensitive) sensitive,
 COUNTIF(src='repository') repos,MIN(projected_ts) first_p,MAX(projected_ts) last_p,MIN(raw_ts) first_v,MAX(raw_ts) last_v
FROM s GROUP BY link,date_diff,direct ORDER BY ids DESC
