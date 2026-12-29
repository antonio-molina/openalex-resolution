CREATE TEMP TABLE xctx_coauthor_refs AS
SELECT DISTINCT n.target_w AS w,n.target_k AS k,n.ref
FROM xctx_name_positions n JOIN `__TEAMS__` team USING(w)
JOIN xctx_target_context t ON t.w=n.target_w AND t.k=n.target_k
WHERE EXISTS(SELECT 1 FROM UNNEST(team.members) u
 WHERE u.k!=n.k AND u.frequency BETWEEN 1 AND 64 AND u.block IS NOT NULL AND
 TRIM(REGEXP_REPLACE(REGEXP_REPLACE(NORMALIZE_AND_CASEFOLD(u.block,NFKD),
     r'\p{M}',''),r'[^\p{L}]+',' ')) IN UNNEST(t.coauthors))
