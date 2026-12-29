WITH invalid AS (
 SELECT w,k,ref,score FROM (__WEAK_SCORE_UNION__)
 WHERE SAFE_CAST(JSON_VALUE(score,'$.points') AS INT64)>7
   OR SAFE_CAST(JSON_VALUE(score,'$.publications') AS INT64)>1
   OR JSON_VALUE(score,'$.kind') IS NOT NULL
), proofs AS (
 SELECT i.w,i.k,i.ref,i.score,SAFE_CAST(JSON_VALUE(item,'$.w') AS INT64) AS peer_w,
  SAFE_CAST(JSON_VALUE(item,'$.k') AS INT64) AS peer_k
 FROM invalid i LEFT JOIN UNNEST(JSON_QUERY_ARRAY(i.score,'$.proof')) item
)
SELECT f.*,peer.block AS peer_block, src.block AS source_block, n.pairs AS peer_pairs,
 d.profile_ref AS drafted_recipient,d.batch_collision
FROM proofs f LEFT JOIN xid_positions peer ON peer.w=f.peer_w AND peer.k=f.peer_k
LEFT JOIN xid_positions src ON src.w=f.w AND src.k=f.k
LEFT JOIN xid_name_keys n ON n.block=peer.block
LEFT JOIN xid_draft d ON d.w=f.w AND d.k=f.k
ORDER BY f.w,f.k,f.peer_w
