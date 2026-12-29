CREATE TEMP TABLE lm_team_anchors AS
WITH frame AS (
 SELECT p.ref,p.w,p.k,p.ts,p.block,p.seed,p.account,p.paper,
  kind,token
 FROM lm_positions p CROSS JOIN UNNEST(p.coauthors) team
 CROSS JOIN UNNEST([
  STRUCT('context_team' AS kind,CONCAT(p.block,'|',team) AS token),
  STRUCT('seed_team' AS kind,IF(p.seed>0,CONCAT(CAST(p.seed AS STRING),'|',team),NULL) AS token)
 ])
 WHERE p.block IS NOT NULL AND token IS NOT NULL AND team!=p.block
), grouped AS (
 SELECT kind,token,ref,
  ARRAY_AGG(STRUCT(w,k,ts,block,seed,account,paper) ORDER BY w DESC,k LIMIT 2) AS witnesses
 FROM frame GROUP BY kind,token,ref
)
SELECT a.kind,a.token,COUNT(*) AS members,
 ARRAY_AGG(STRUCT(a.ref,p.n,p.state,a.witnesses) ORDER BY p.account IS NOT NULL DESC,p.n DESC,a.ref LIMIT 5) AS anchors
FROM grouped a JOIN lm_profiles p USING(ref)
WHERE p.unique_works AND p.account_count<=1 AND p.name_count<=16
GROUP BY a.kind,a.token
HAVING COUNT(*)>=2
