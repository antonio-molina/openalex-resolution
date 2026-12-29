CREATE TEMP TABLE lm_base_hits
PARTITION BY RANGE_BUCKET(shard, GENERATE_ARRAY(0, 8, 1)) AS
WITH comparison AS (
 SELECT a.ref AS source,b.ref AS target,a.kind,LEFT(a.token,500) AS signal,
 k.members,i AS l,j AS r,b.n AS target_n,b.state AS target_state
 FROM lm_base_posts a JOIN lm_base_anchors k USING(kind,token)
 CROSS JOIN UNNEST(k.anchors) b
 CROSS JOIN UNNEST(a.witnesses) i CROSS JOIN UNNEST(b.witnesses) j
 WHERE a.ref!=b.ref AND i.paper!=j.paper AND i.w!=j.w
   AND (a.kind!='seed_variant' OR k.members<=32)
 QUALIFY ROW_NUMBER() OVER(PARTITION BY a.ref,b.ref,a.kind
  ORDER BY (i.block=j.block) DESC,(i.seed=j.seed AND i.seed>0) DESC,
   i.w DESC,j.w DESC,i.k,j.k,a.token)=1
)
SELECT *,FARM_FINGERPRINT(source) & 7 AS shard FROM comparison
