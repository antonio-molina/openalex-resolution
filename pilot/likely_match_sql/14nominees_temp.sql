CREATE TEMP TABLE likely_nominees AS
WITH hits AS (
 SELECT f.id,p.ref, 'seed' AS path,p.w,p.k,p.ts,p.paper,
  EXISTS(SELECT 1 FROM UNNEST(p.institutions) a WHERE a IN UNNEST(f.institutions)) AS aff,
  EXISTS(SELECT 1 FROM UNNEST(p.coauthors) a WHERE a IN UNNEST(f.coauthors)) AS team,
  p.block=f.block AS same_name
 FROM likely_focal f JOIN likely_postings p USING(seed)
 WHERE f.seed>0 AND (f.w!=p.w OR f.k!=p.k)
 UNION ALL
 SELECT f.id,p.ref,'account',p.w,p.k,p.ts,p.paper,FALSE,FALSE,p.block=f.block
 FROM likely_focal f JOIN likely_postings p USING(account) WHERE f.w!=p.w OR f.k!=p.k
 UNION ALL
 SELECT f.id,p.ref,'context',p.w,p.k,p.ts,p.paper,
  EXISTS(SELECT 1 FROM UNNEST(p.institutions) a WHERE a IN UNNEST(f.institutions)),
  EXISTS(SELECT 1 FROM UNNEST(p.coauthors) a WHERE a IN UNNEST(f.coauthors)),TRUE
 FROM likely_focal f JOIN likely_postings p USING(block)
 WHERE (f.w!=p.w OR f.k!=p.k) AND
  (EXISTS(SELECT 1 FROM UNNEST(p.institutions) a WHERE a IN UNNEST(f.institutions))
   OR EXISTS(SELECT 1 FROM UNNEST(p.coauthors) a WHERE a IN UNNEST(f.coauthors)))
), scored AS (
 SELECT id,ref,LOGICAL_OR(path='account') AS account_hit,LOGICAL_OR(path='seed') AS seed_hit,
  LOGICAL_OR(aff) AS aff,LOGICAL_OR(team) AS team,LOGICAL_OR(same_name) AS same_name,
  COUNT(DISTINCT IF(aff OR team,paper,NULL)) AS context_papers,
  ARRAY_AGG(STRUCT(w,k,ts) ORDER BY aff DESC,team DESC,same_name DESC,ts DESC,w,k LIMIT 6) AS witnesses
 FROM hits GROUP BY id,ref
)
SELECT *, COUNT(*) OVER(PARTITION BY id) AS candidate_count
FROM scored
QUALIFY ROW_NUMBER() OVER(PARTITION BY id ORDER BY account_hit DESC,
 (CAST(seed_hit AS INT64)*2+CAST(aff AS INT64)+CAST(team AS INT64)*2) DESC,same_name DESC,context_papers DESC,ref)<=12
