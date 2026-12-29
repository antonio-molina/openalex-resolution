WITH counts AS (
 SELECT f.id,COUNT(DISTINCT p.ref) AS name_refs
 FROM likely_focal f LEFT JOIN likely_postings p USING(block) GROUP BY f.id
), options AS (
 SELECT id,ARRAY_AGG(STRUCT(ref,account_hit,seed_hit,aff,team,context_papers,witnesses)
  ORDER BY account_hit DESC,seed_hit DESC,team DESC,aff DESC,context_papers DESC,ref) AS candidates,
  MAX(candidate_count) AS candidate_count
 FROM likely_nominees GROUP BY id
)
SELECT TO_JSON_STRING(STRUCT(f.id,f.w,f.k,f.ts,f.ref,f.stratum,f.size,
 n.name_refs,COALESCE(o.candidate_count,0) AS candidate_count,o.candidates)) AS payload
FROM likely_focal f JOIN counts n USING(id) LEFT JOIN options o USING(id)
