WITH scored AS (
 SELECT seed,positions,seed_score_native(__NATIVE_PAYLOAD__,TRUE) AS output
 FROM scale_seed_blocks s LEFT JOIN scale_checked_guards g USING(seed) WHERE seed IN (__PILOT_SEEDS__)
)
SELECT seed,positions,output.cluster_count,output.participants,output.moved,output.profile_count,
 output.redirects,output.rejected
FROM scored ORDER BY seed
