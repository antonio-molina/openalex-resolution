WITH keys AS (
 SELECT id, COUNT(*) copies,COUNT(DISTINCT ts) times,
 COUNTIF(ts<TIMESTAMP '2026-06-27') early,
 COUNTIF(EXTRACT(YEAR FROM pub)=2026) in_2026
 FROM raw_all GROUP BY id
)
SELECT copies,n,early,COUNT(*) ids,COUNTIF(times!=copies) bad_ts,
 COUNTIF(in_2026 IS DISTINCT FROM n) date_count_errors,SUM(year_diff) year_disagreements,
 COUNTIF(s.id IS NULL OR TRIM(s.id)='') missing_key
FROM raw_scope s LEFT JOIN keys k USING(id)
GROUP BY copies,n,early ORDER BY ids DESC
