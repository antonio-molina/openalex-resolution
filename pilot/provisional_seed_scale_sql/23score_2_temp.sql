CREATE TEMP TABLE scale_score_2 AS
SELECT seed,positions,seed_score_native(__NATIVE_PAYLOAD__,MOD(seed,4096)=0) AS outcome
FROM scale_seed_blocks s LEFT JOIN scale_checked_guards g USING(seed) WHERE shard BETWEEN 8 AND 11
