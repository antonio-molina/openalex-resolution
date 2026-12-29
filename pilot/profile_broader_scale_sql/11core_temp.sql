CREATE TEMP TABLE os_core
PARTITION BY RANGE_BUCKET(shard, GENERATE_ARRAY(0, 4, 1)) AS
SELECT MOD(b.w,4) AS shard,b.w,b.k,b.ts,p.ref,p.state,b.account,b.block,b.paper,FALSE AS held,
 p.ref AS previous_ref,p.state AS previous_state
FROM `__BASE__` b LEFT JOIN `__MAP__` m ON m.source=b.ref
JOIN `__ROUND6__` p ON p.ref=COALESCE(m.target,b.ref)
