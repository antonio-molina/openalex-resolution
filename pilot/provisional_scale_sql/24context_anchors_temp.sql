CREATE TEMP TABLE context_anchors AS
SELECT c.seed,c.block,c.affiliation_key,c.topic,c.profile_ref,
       ARRAY_AGG(STRUCT(c.w,c.k,c.ts) ORDER BY c.ts DESC,c.w,c.k LIMIT 1)[OFFSET(0)] AS peer
FROM context_positions c JOIN profile_catalog p USING(profile_ref)
WHERE c.seed!=0 AND p.active AND p.name_count=1 AND p.names[SAFE_OFFSET(0)]=c.block
GROUP BY c.seed,c.block,c.affiliation_key,c.topic,c.profile_ref
