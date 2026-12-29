SELECT q.w,q.k,q.institutions,q.coauthors,
 IFNULL(r.institution_refs,0) AS institution_refs,IFNULL(r.coauthor_refs,0) AS coauthor_refs
FROM xctx_target_context q LEFT JOIN xctx_candidate_refs r USING(w,k)
ORDER BY w,k
