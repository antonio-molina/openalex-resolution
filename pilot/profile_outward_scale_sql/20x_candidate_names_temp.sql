CREATE TEMP TABLE os_candidate_names AS
WITH relevant AS (
 SELECT w,k,ts,source AS ref FROM os_routes WHERE rule IN ('same_effective_orcid','openalex_id_with_context','cross_id_context')
 UNION DISTINCT SELECT p.w,p.k,p.ts,target AS ref FROM os_routes,UNNEST(witnesses) p
    WHERE rule IN ('same_effective_orcid','openalex_id_with_context','cross_id_context')
)
SELECT p.w,p.k,p.ts,p.ref,p.block,p.paper
FROM relevant r JOIN os_core p USING(w,k,ts,ref)
