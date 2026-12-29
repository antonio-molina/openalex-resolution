CREATE TEMP TABLE os_features
PARTITION BY RANGE_BUCKET(shard, GENERATE_ARRAY(0, 4, 1)) AS
SELECT MOD(w,4) AS shard,w,k,ts,seed,institutions,coauthors
FROM `__FEATURES__`
