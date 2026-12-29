WITH p AS (
 SELECT id, COUNT(*) n,COUNT(DISTINCT ts) times FROM projected GROUP BY id
), v AS (
 SELECT id, COUNT(*) m,COUNT(DISTINCT ts) times FROM versions GROUP BY id
)
SELECT n,m,COUNT(*) ids,COUNTIF(p.times!=n) bad_projected,COUNTIF(v.times!=m) bad_raw
FROM p LEFT JOIN v USING(id) GROUP BY n,m ORDER BY ids DESC
