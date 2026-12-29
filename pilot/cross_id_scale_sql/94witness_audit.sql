WITH proof AS (
 SELECT d.w,d.k,d.profile_ref,JSON_VALUE(witness,'$.name_rule') AS name_rule,
   SAFE_CAST(JSON_VALUE(witness,'$.w') AS INT64) AS peer_w,
   SAFE_CAST(JSON_VALUE(witness,'$.k') AS INT64) AS peer_k,
   SAFE_CAST(JSON_VALUE(witness,'$.group') AS INT64) AS publication_group
 FROM xid_draft d CROSS JOIN UNNEST(JSON_QUERY_ARRAY(d.proof)) witness WHERE NOT d.batch_collision
), exact AS (
 SELECT proof.*,p.ref AS peer_ref,h.ts AS peer_version
 FROM proof LEFT JOIN xid_positions p ON p.w=proof.peer_w AND p.k=proof.peer_k
 LEFT JOIN xid_headers h ON h.w=proof.peer_w
), counted AS (
 SELECT w,k,COUNT(*) AS witnesses,COUNT(DISTINCT peer_w) AS works,COUNT(DISTINCT publication_group) AS families,
  COUNTIF(peer_ref IS DISTINCT FROM profile_ref OR peer_w=w OR peer_version IS NULL OR name_rule IS NULL) AS invalid
 FROM exact GROUP BY w,k
)
SELECT COUNT(*) AS audited_attachments,COUNTIF(witnesses!=2 OR works!=2 OR families!=2 OR invalid>0) AS invalid
FROM counted
