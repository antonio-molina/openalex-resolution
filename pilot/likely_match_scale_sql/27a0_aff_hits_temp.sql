CREATE TEMP TABLE lm_aff_hits0
PARTITION BY RANGE_BUCKET(shard, GENERATE_ARRAY(0, 8, 1)) AS
WITH focus AS (
 SELECT p.ref,p.w,p.k,p.ts,p.block,p.seed,p.account,p.paper,kind,token
 FROM lm_positions p JOIN lm_works h USING(w,ts)
 CROSS JOIN UNNEST(p.institutions) aff
 CROSS JOIN UNNEST([
  STRUCT('context_aff' AS kind,CONCAT(p.block,'|',aff) AS token),
  STRUCT('context_aff_field' AS kind,IF(h.subfield IS NULL,NULL,CONCAT(p.block,'|',aff,'|',h.subfield)) AS token),
  STRUCT('seed_aff' AS kind,IF(p.seed>0,CONCAT(CAST(p.seed AS STRING),'|',aff),NULL) AS token)
 ])
 WHERE p.block IS NOT NULL AND token IS NOT NULL AND FARM_FINGERPRINT(CONCAT(kind,'|',token)) & 3=0
)
SELECT p.ref AS source,FARM_FINGERPRINT(p.ref) & 7 AS shard,b.ref AS target,p.kind,LEFT(p.token,500) AS signal,k.members,
 STRUCT(p.w,p.k,p.ts,p.block,p.seed,p.account,p.paper) AS l,j AS r,b.n AS target_n,b.state AS target_state
FROM focus p JOIN (SELECT * FROM lm_aff_anchor_shards WHERE shard=0) k USING(kind,token) CROSS JOIN UNNEST(k.anchors) b
CROSS JOIN UNNEST(b.witnesses) j
WHERE p.ref!=b.ref AND p.paper!=j.paper AND p.w!=j.w
QUALIFY ROW_NUMBER() OVER(PARTITION BY p.ref,b.ref,p.kind
 ORDER BY (p.block=j.block) DESC,(p.seed=j.seed AND p.seed>0) DESC,
 p.w DESC,j.w DESC,p.k,j.k,p.token)=1
