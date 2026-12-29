CREATE TEMP TABLE eq_est_pairs AS
SELECT a.ref AS left_ref,b.ref AS right_ref,p.block,p.seed,p.topic,p.topic_basis,p.coauthor,p.signal,
 a.witness AS left_witness,b.witness AS right_witness
FROM eq_est_buckets p CROSS JOIN UNNEST(peers) a CROSS JOIN UNNEST(peers) b
JOIN sub_profiles ap ON ap.ref=a.ref JOIN sub_profiles bp ON bp.ref=b.ref
WHERE a.ref<b.ref AND a.witness.w!=b.witness.w AND a.witness.paper!=b.witness.paper
 AND (ap.account IS NULL OR bp.account IS NULL OR ap.account=bp.account)
QUALIFY ROW_NUMBER() OVER(PARTITION BY a.ref,b.ref
 ORDER BY p.topic_basis!='same_primary_topic',p.seed,p.topic,p.signal,p.coauthor)=1
