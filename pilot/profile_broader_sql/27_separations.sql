WITH remapped AS (
 SELECT COALESCE(a.target,v.a) AS a,COALESCE(b.target,v.b) AS b
 FROM `__MANUAL__` v LEFT JOIN `__MAP__` a ON a.source=v.a LEFT JOIN `__MAP__` b ON b.source=v.b
)
SELECT DISTINCT r.a,r.b FROM remapped r JOIN bp_refs l ON l.ref=r.a JOIN bp_refs q ON q.ref=r.b
