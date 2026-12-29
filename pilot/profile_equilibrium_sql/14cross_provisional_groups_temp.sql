CREATE TEMP TABLE eq_cross_groups AS
WITH choices AS (
 SELECT block,signature,coauthor_a,coauthor_b,b.size,p.ref,p.n,p.witness,
 TO_JSON_STRING(ARRAY(SELECT i.ref FROM UNNEST(b.peers) i ORDER BY i.ref)) AS member_key
 FROM eq_cross_buckets b CROSS JOIN UNNEST(b.peers) p
 QUALIFY b.size=MAX(b.size) OVER(PARTITION BY p.ref)
), eligible AS (
 SELECT ref FROM choices GROUP BY ref HAVING COUNT(DISTINCT member_key)=1
), selected AS (
 SELECT c.* FROM choices c JOIN eligible USING(ref)
 QUALIFY ROW_NUMBER() OVER(PARTITION BY ref ORDER BY signature,coauthor_a,coauthor_b)=1
)
SELECT block,signature,coauthor_a,coauthor_b,
 ARRAY_AGG(ref ORDER BY n DESC,ref)[OFFSET(0)] AS survivor,
 ARRAY_AGG(ref ORDER BY ref) AS members,COUNT(*) AS source_profiles,SUM(n) AS bylines,
 ARRAY_AGG(witness ORDER BY witness.ts DESC,witness.w,witness.k LIMIT 64) AS witnesses
FROM selected GROUP BY block,signature,coauthor_a,coauthor_b HAVING COUNT(*)>=2
