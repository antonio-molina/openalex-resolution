CREATE TEMP TABLE os_core
PARTITION BY RANGE_BUCKET(shard, GENERATE_ARRAY(0, 4, 1)) AS
SELECT MOD(w,4) AS shard,w,k,ts,profile_ref AS ref,profile_state AS state,account,block,paper,held,
 previous_ref,previous_state
FROM `__DRAFT__`
