CREATE TEMP TABLE lm_base_posts AS
SELECT k.kind,k.token,p.ref,
 ARRAY_AGG(STRUCT(p.w,p.k,p.ts,p.block,p.seed,p.account,p.paper) ORDER BY p.w DESC,p.k LIMIT 2) AS witnesses
FROM lm_positions p
CROSS JOIN UNNEST(ARRAY_CONCAT(
 IF(p.account IS NULL,[],[STRUCT('orcid' AS kind,p.account AS token)]),
 IF(p.seed>0 AND p.block IS NOT NULL,
  [STRUCT('seed_name' AS kind,CONCAT(CAST(p.seed AS STRING),'|',p.block) AS token),
   STRUCT('seed_variant' AS kind,CAST(p.seed AS STRING) AS token)],[])
)) k
GROUP BY k.kind,k.token,p.ref
