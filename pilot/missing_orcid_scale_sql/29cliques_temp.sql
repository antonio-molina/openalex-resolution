CREATE TEMP TABLE m_cliques AS
SELECT n.signature,COUNT(*) AS member_count,COUNTIF(i.role='target') AS target_count,
       COUNT(DISTINCT IF(i.role='anchor',i.profile_ref,NULL)) AS anchors,
       MIN(IF(i.role='anchor',i.profile_ref,NULL)) AS anchor_ref,
       ARRAY_AGG(STRUCT(n.w,n.k,i.ts) ORDER BY n.w,n.k LIMIT 1)[OFFSET(0)] AS first_member
FROM m_neighborhoods n JOIN m_inventory i USING(w,k)
WHERE n.signature IS NOT NULL
GROUP BY n.signature
HAVING COUNT(*)=MAX(n.n) AND COUNTIF(i.role='target')>0
