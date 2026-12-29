CREATE TEMP TABLE xctx_affiliation_keys AS
WITH wanted AS (
 SELECT DISTINCT n.w,n.k
 FROM xctx_name_positions n JOIN xctx_target_context t ON t.w=n.target_w AND t.k=n.target_k
 WHERE ARRAY_LENGTH(t.institutions)>0
)
SELECT p.w,p.k,__AFFILIATION_KEYS__ AS keys
FROM wanted p JOIN `__AFFILIATIONS__` a USING(w)
