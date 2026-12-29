WITH evidence AS (
 SELECT d.w,d.k,d.ts,d.profile_ref,d.peer,d.reason_code,d.account,d.peer_block
 FROM established_delta d
), verified AS (
 SELECT COUNT(*) AS attachments,
        COUNTIF(t.w IS NULL OR t.profile_ref IS NOT NULL OR p.w IS NULL OR p.profile_ref IS DISTINCT FROM d.profile_ref
          OR NOT IFNULL(g.active,FALSE) OR p.block IS DISTINCT FROM d.peer_block
          OR d.reason_code='same_orcid_compatible_name' AND (d.account IS DISTINCT FROM t.account OR d.account IS DISTINCT FROM p.account)
          OR d.reason_code='same_seed_name_affiliation_topic' AND (t.seed IS DISTINCT FROM p.seed OR t.block IS DISTINCT FROM p.block)) AS bad_witness
 FROM evidence d
 LEFT JOIN inventory t USING(w,k,ts) LEFT JOIN inventory p ON p.w=d.peer.w AND p.k=d.peer.k AND p.ts=d.peer.ts
 LEFT JOIN profile_catalog g ON g.profile_ref=d.profile_ref
), declined AS (
 SELECT COUNT(*) AS prior_declined_positions,COUNTIF(profile_state='provisional') AS prior_declined_still_provisional
 FROM draft_index WHERE w=4210583209 AND k=1
)
SELECT * FROM verified CROSS JOIN declined
