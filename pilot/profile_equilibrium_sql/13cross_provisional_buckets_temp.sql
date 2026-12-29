CREATE TEMP TABLE eq_cross_buckets AS
WITH byline AS (
 SELECT p.block,p.ref,p.w,p.k,p.ts,p.paper,signature,s.n,
  ARRAY(SELECT DISTINCT x.block FROM UNNEST(t.members) x WHERE x.k!=p.k
        AND x.block!=p.block ORDER BY x.block) AS rare
 FROM `__POSITIONS__` p JOIN sub_profiles s USING(ref)
 JOIN eq_rare_teams t USING(w)
 CROSS JOIN UNNEST(p.institutions) affiliation_key JOIN eq_raw_keys ON affiliation_key=signature
 WHERE p.state='provisional' AND s.safe AND s.account IS NULL
), postings AS (
 SELECT block,signature,a AS coauthor_a,b AS coauthor_b,ref,ANY_VALUE(n) AS n,
 ARRAY_AGG(STRUCT(w,k,ts,paper) ORDER BY ts DESC,w,k LIMIT 1)[OFFSET(0)] AS witness
 FROM byline CROSS JOIN UNNEST(rare) a CROSS JOIN UNNEST(rare) b
 WHERE a<b
 GROUP BY block,signature,a,b,ref
)
SELECT block,signature,coauthor_a,coauthor_b,COUNT(*) AS size,
 ARRAY_AGG(STRUCT(ref,n,witness) ORDER BY n DESC,ref LIMIT 64) AS peers
FROM postings GROUP BY block,signature,coauthor_a,coauthor_b
HAVING COUNT(*) BETWEEN 2 AND 64 AND SUM(n)<=256
