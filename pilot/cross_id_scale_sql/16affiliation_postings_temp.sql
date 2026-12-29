CREATE TEMP TABLE xid_affiliation_postings
PARTITION BY RANGE_BUCKET(shard, GENERATE_ARRAY(0, 16, 1)) AS
SELECT MOD(a.w,16) AS shard,a.w,k,ARRAY_AGG(DISTINCT key ORDER BY key) AS institutions
FROM `__AFFILIATIONS__` a CROSS JOIN UNNEST(a.affiliations) position WITH OFFSET k
CROSS JOIN UNNEST(position.raw) raw JOIN xid_affiliation_dictionary d USING(raw)
CROSS JOIN UNNEST(d.keys) key
GROUP BY shard,a.w,k
