CREATE TEMP TABLE xid_affiliation_hashes
PARTITION BY RANGE_BUCKET(shard, GENERATE_ARRAY(0, 16, 1)) AS
SELECT shard,w,k,ARRAY(SELECT TO_BASE64(SUBSTR(SHA256(key),1,16)) FROM UNNEST(institutions) key) AS institutions
FROM xid_affiliation_postings
