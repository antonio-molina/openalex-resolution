SELECT y,reason,COUNT(*) AS positions,COUNT(DISTINCT ref) AS profiles
FROM update_delta GROUP BY y,reason ORDER BY y DESC,reason
