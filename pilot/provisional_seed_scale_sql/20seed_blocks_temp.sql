CREATE TEMP TABLE scale_seed_blocks
PARTITION BY RANGE_BUCKET(shard, GENERATE_ARRAY(0, 16, 1)) AS
SELECT MOD(seed,16) AS shard,seed,ARRAY_AGG(feature ORDER BY feature.w,feature.k) AS payload,
       COUNT(*) AS positions
FROM scale_bylines GROUP BY shard,seed
