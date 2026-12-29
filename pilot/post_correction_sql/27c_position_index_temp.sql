CREATE TEMP TABLE corrected_seed_position_index
PARTITION BY RANGE_BUCKET(shard, GENERATE_ARRAY(0, 8, 1)) AS
SELECT MOD(seed,8) AS shard,* FROM corrected_generic_positions
