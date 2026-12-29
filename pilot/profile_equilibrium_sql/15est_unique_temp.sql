CREATE TEMP TABLE eq_est_unique AS
WITH adjacency AS (
 SELECT left_ref AS ref,right_ref AS peer FROM eq_est_pairs
 UNION ALL SELECT right_ref,left_ref FROM eq_est_pairs
 UNION ALL SELECT ref,ref FROM (SELECT left_ref AS ref FROM eq_est_pairs UNION DISTINCT SELECT right_ref FROM eq_est_pairs)
), neighborhoods AS (
 SELECT a.ref,COUNT(*) AS n,
  TO_JSON_STRING(ARRAY_AGG(a.peer ORDER BY a.peer LIMIT 64)) AS signature
 FROM adjacency a GROUP BY a.ref HAVING COUNT(*) BETWEEN 2 AND 64
), complete_subsets AS (
 SELECT h.signature,ARRAY_AGG(h.ref ORDER BY p.n DESC,h.ref) AS members
 FROM neighborhoods h JOIN sub_profiles p USING(ref)
 GROUP BY h.signature HAVING COUNT(*)=MAX(h.n)
), routes AS (
 SELECT g.members[OFFSET(0)] AS target,previous_ref
 FROM complete_subsets g CROSS JOIN UNNEST(g.members) previous_ref WITH OFFSET i WHERE i>0
)
SELECT r.*,p.block,p.seed,p.topic,p.topic_basis,p.coauthor,p.signal,
 IF(p.left_ref=r.previous_ref,p.left_witness,p.right_witness) AS source_witness,
 IF(p.left_ref=r.target,p.left_witness,p.right_witness) AS target_witness
FROM routes r JOIN eq_est_pairs p ON p.left_ref=LEAST(r.previous_ref,r.target) AND p.right_ref=GREATEST(r.previous_ref,r.target)
