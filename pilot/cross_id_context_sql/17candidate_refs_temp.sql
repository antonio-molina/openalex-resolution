CREATE TEMP TABLE xctx_candidate_refs AS
WITH institution_refs AS (
 SELECT DISTINCT n.target_w AS w,n.target_k AS k,n.ref
 FROM xctx_name_positions n JOIN xctx_affiliation_keys a USING(w,k)
 JOIN xctx_target_context t ON t.w=n.target_w AND t.k=n.target_k
 WHERE EXISTS(SELECT 1 FROM UNNEST(a.keys) q WHERE q IN UNNEST(t.institutions))
), contextual_refs AS (
 SELECT w,k,ref,'institution' AS route FROM institution_refs
 UNION ALL SELECT w,k,ref,'coauthor' FROM xctx_coauthor_refs
)
SELECT w,k,COUNT(DISTINCT ref) AS refs,
 COUNT(DISTINCT IF(route='institution',ref,NULL)) AS institution_refs,
 COUNT(DISTINCT IF(route='coauthor',ref,NULL)) AS coauthor_refs,
 IF(COUNT(DISTINCT ref)<=192,ARRAY_AGG(DISTINCT ref ORDER BY ref LIMIT 192),[]) AS candidates
FROM contextual_refs GROUP BY w,k
