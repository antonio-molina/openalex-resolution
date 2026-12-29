CREATE TEMP TABLE corrected_slim_affiliations
PARTITION BY RANGE_BUCKET(shard, GENERATE_ARRAY(0, 8, 1)) AS
SELECT MOD(seed,8) AS shard,seed,kind,signature,w,k,MIN(evidence_offset) AS evidence_offset
FROM corrected_affiliation_keys GROUP BY shard,seed,kind,signature,w,k
