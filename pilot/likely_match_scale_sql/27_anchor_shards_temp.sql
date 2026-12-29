CREATE TEMP TABLE lm_aff_anchor_shards
PARTITION BY RANGE_BUCKET(shard, GENERATE_ARRAY(0, 4, 1)) AS
SELECT *,FARM_FINGERPRINT(CONCAT(kind,'|',token)) & 3 AS shard
FROM lm_aff_anchors
