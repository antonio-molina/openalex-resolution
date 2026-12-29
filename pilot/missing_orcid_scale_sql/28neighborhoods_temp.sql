CREATE TEMP TABLE m_neighborhoods AS
WITH adjacency AS (
 SELECT w1 AS w,k1 AS k,w2 AS peer_w,k2 AS peer_k FROM m_edges
 UNION ALL SELECT w2,k2,w1,k1 FROM m_edges
 UNION ALL SELECT w1,k1,w1,k1 FROM m_edges
 UNION ALL SELECT w2,k2,w2,k2 FROM m_edges
), distinct_neighbors AS (
 SELECT DISTINCT w,k,peer_w,peer_k FROM adjacency
), neighborhoods AS (
 SELECT w,k,COUNT(*) AS n,ARRAY_AGG(STRUCT(peer_w,peer_k) ORDER BY peer_w,peer_k LIMIT 160) AS peers
 FROM distinct_neighbors GROUP BY w,k
)
SELECT w,k,n,IF(n<=160,SHA256(TO_JSON_STRING(peers)),NULL) AS signature
FROM neighborhoods
