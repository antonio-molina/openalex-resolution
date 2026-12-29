SELECT p.reason,SUM(CAST(p.n AS INT64)) AS pairs
FROM scale_scored s,UNNEST(s.outcome.rejected) p GROUP BY p.reason ORDER BY p.reason
