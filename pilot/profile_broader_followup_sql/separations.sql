CREATE TEMP TABLE os_separations AS
SELECT DISTINCT LEAST(COALESCE(a.b,m.a),COALESCE(b.b,m.b)) AS a,
 GREATEST(COALESCE(a.b,m.a),COALESCE(b.b,m.b)) AS b
FROM ar_manual m LEFT JOIN ar_y01 a ON a.a=m.a LEFT JOIN ar_y01 b ON b.a=m.b
WHERE COALESCE(a.b,m.a)!=COALESCE(b.b,m.b)
