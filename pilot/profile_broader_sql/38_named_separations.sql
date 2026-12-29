WITH remapped AS (
 SELECT COALESCE(a.target,v.a) AS a,COALESCE(b.target,v.b) AS b
 FROM `__MANUAL__` v LEFT JOIN `__MAP__` a ON a.source=v.a LEFT JOIN `__MAP__` b ON b.source=v.b
), relevant AS (SELECT ref FROM bp_named_refs UNION DISTINCT SELECT ref FROM bp_refs)
SELECT DISTINCT r.a,r.b FROM remapped r JOIN relevant l ON l.ref=r.a JOIN relevant q ON q.ref=r.b
