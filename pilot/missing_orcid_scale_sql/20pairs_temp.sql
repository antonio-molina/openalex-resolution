CREATE TEMP TABLE m_pairs AS
SELECT a.w AS w1,a.k AS k1,b.w AS w2,b.k AS k2,
       ARRAY_AGG(a.peer ORDER BY a.peer) AS collaborators
FROM m_teams a JOIN m_teams b ON a.block=b.block AND a.peer=b.peer AND a.w<b.w
WHERE a.doi IS NULL OR b.doi IS NULL OR a.doi!=b.doi
GROUP BY w1,k1,w2,k2 HAVING COUNT(*)>=2
