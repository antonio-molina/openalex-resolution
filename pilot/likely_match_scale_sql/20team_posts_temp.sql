CREATE TEMP TABLE lm_team_posts AS
SELECT kind,token,p.ref,
 ARRAY_AGG(STRUCT(p.w,p.k,p.ts,p.block,p.seed,p.account,p.paper) ORDER BY p.w DESC,p.k LIMIT 2) AS witnesses
FROM lm_positions p CROSS JOIN UNNEST(p.coauthors) team
CROSS JOIN UNNEST([
 STRUCT('context_team' AS kind,CONCAT(p.block,'|',team) AS token),
 STRUCT('seed_team' AS kind,IF(p.seed>0,CONCAT(CAST(p.seed AS STRING),'|',team),NULL) AS token)
])
WHERE p.block IS NOT NULL AND team!=p.block AND token IS NOT NULL
GROUP BY kind,token,p.ref
