CREATE TEMP TABLE po_merge_separations AS
SELECT DISTINCT LEAST(COALESCE(a.target,m.a),COALESCE(b.target,m.b)) AS a,
                 GREATEST(COALESCE(a.target,m.a),COALESCE(b.target,m.b)) AS b
FROM `__MANUAL__` m LEFT JOIN `__ROUTES__` a ON m.a=a.source
LEFT JOIN `__ROUTES__` b ON m.b=b.source
