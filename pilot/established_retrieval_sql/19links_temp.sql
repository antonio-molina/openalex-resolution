CREATE TEMP TABLE ef_links AS
SELECT DISTINCT i.control_ref AS source,r.target
FROM ef_ranked r JOIN ef_incoming i USING(w,k,ts)
WHERE r.rule IN ('same_effective_orcid','openalex_id_with_context','cross_id_context')
