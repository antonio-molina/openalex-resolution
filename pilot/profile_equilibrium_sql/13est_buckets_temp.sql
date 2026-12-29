CREATE TEMP TABLE eq_est_buckets AS
WITH support AS (
 SELECT p.block,p.seed,t.topic,t.topic_basis,t.coauthor,signal,p.ref,
 ARRAY_AGG(STRUCT(p.w,p.k,p.ts,p.paper) ORDER BY p.ts DESC,p.w,p.k LIMIT 1)[OFFSET(0)] AS witness
 FROM `__POSITIONS__` p JOIN sub_profiles sp USING(ref)
 JOIN `__HEADERS__` h ON h.w=p.w AND h.ts=p.ts
 CROSS JOIN UNNEST(p.institutions) signal
 CROSS JOIN UNNEST(ARRAY_CONCAT(
   IF(h.topic>0,[STRUCT(h.topic AS topic,'same_primary_topic' AS topic_basis,'' AS coauthor)],[]),
   ARRAY(SELECT AS STRUCT h.topic_family AS topic,'same_subfield_and_distinctive_coauthor' AS topic_basis,peer AS coauthor
     FROM UNNEST(p.coauthors) peer WHERE h.topic_family>0 AND peer!=p.block)
 )) t
 WHERE p.state='grouped' AND sp.safe AND p.seed>0
   AND p.ref NOT IN UNNEST(__MANUAL__)
 GROUP BY p.block,p.seed,t.topic,t.topic_basis,t.coauthor,signal,p.ref
)
SELECT block,seed,topic,topic_basis,coauthor,signal,ARRAY_AGG(STRUCT(ref,witness) ORDER BY ref LIMIT 64) AS peers
FROM support GROUP BY block,seed,topic,topic_basis,coauthor,signal HAVING COUNT(*) BETWEEN 2 AND 64
