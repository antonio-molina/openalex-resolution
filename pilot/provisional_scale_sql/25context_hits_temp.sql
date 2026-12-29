CREATE TEMP TABLE context_hits AS
WITH exact_keys AS (
 SELECT seed,block,affiliation_key,topic,COUNT(*) AS candidates FROM context_anchors
 GROUP BY seed,block,affiliation_key,topic
)
SELECT t.w,t.k,t.ts,p.profile_ref,p.peer,p.block AS peer_block,CAST(NULL AS STRING) AS account,
       'normalized_full_name' AS name_operation,'same_seed_name_affiliation_topic' AS reason_code,t.affiliation_key,t.topic
FROM context_positions t JOIN exact_keys b USING(seed,block,affiliation_key,topic)
JOIN context_anchors p USING(seed,block,affiliation_key,topic)
WHERE t.profile_ref IS NULL AND b.candidates<=64
QUALIFY ROW_NUMBER() OVER(PARTITION BY t.w,t.k,p.profile_ref ORDER BY p.peer.ts DESC,p.peer.w,p.peer.k,t.affiliation_key)=1
