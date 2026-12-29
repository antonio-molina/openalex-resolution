CREATE TEMP TABLE os_final
PARTITION BY RANGE_BUCKET(shard, GENERATE_ARRAY(0, 4, 1)) AS
SELECT p.shard,p.w,p.k,p.ts,p.ref AS input_ref,p.state AS input_state,p.previous_ref,p.previous_state,
 COALESCE(a.target,m.target,p.ref) AS profile_ref,
 IF(a.target IS NOT NULL,'grouped',p.state) AS state,
 p.account,p.paper,p.block,p.held
FROM os_core p LEFT JOIN os_attachments a ON a.w=p.w AND a.k=p.k AND a.ts=p.ts AND a.source=p.ref
LEFT JOIN os_merges m ON m.source=p.ref
