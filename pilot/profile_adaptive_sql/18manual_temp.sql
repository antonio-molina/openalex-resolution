CREATE TEMP TABLE ar_manual AS
SELECT DISTINCT LEAST(COALESCE(a.target,s.a),COALESCE(b.target,s.b)) AS a,
 GREATEST(COALESCE(a.target,s.a),COALESCE(b.target,s.b)) AS b
FROM `__MANUAL__` s LEFT JOIN `__RETIRED__` a ON a.source=s.a
LEFT JOIN `__RETIRED__` b ON b.source=s.b
