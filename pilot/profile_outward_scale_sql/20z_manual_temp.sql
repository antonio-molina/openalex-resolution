CREATE TEMP TABLE os_separations AS
SELECT DISTINCT LEAST(COALESCE(a.target,m.a),COALESCE(b.target,m.b)) AS a,
                 GREATEST(COALESCE(a.target,m.a),COALESCE(b.target,m.b)) AS b
FROM `__MANUAL__` m LEFT JOIN `__ROUTES__` a ON a.source=m.a
LEFT JOIN `__ROUTES__` b ON b.source=m.b
WHERE COALESCE(a.target,m.a)!=COALESCE(b.target,m.b)
