CREATE TEMP TABLE ct_mentions
PARTITION BY RANGE_BUCKET(shard, GENERATE_ARRAY(0, 8, 1)) AS
SELECT MOD(MOD(FARM_FINGERPRINT(p.block),8)+8,8) AS shard,FARM_FINGERPRINT(p.block) AS name_key,
 p.w,p.ts,p.k,p.profile_ref,p.state,p.account,p.paper,h.year,t.peers
FROM `__FINAL__` p JOIN ct_teams t USING(w,ts)
JOIN `__WORKS__` h USING(w,ts)
WHERE NOT p.held AND ARRAY_LENGTH(REGEXP_EXTRACT_ALL(p.block,r'[\p{L}]{2,}'))>=2
