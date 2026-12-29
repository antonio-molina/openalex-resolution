WITH signatures AS (
 SELECT TO_HEX(SHA256(CONCAT(CAST(w AS STRING),'|',CAST(k AS STRING),'|',source_updated_at,'|',profile_ref,'|',
       CAST(peer_w AS STRING),'|',CAST(peer_k AS STRING),'|',peer_source_updated_at,'|',reason_code))) AS sig
 FROM m_review_export
)
SELECT COUNT(*) AS n,
       COALESCE(BIT_XOR(CAST(CONCAT('0x',SUBSTR(sig,1,15)) AS INT64)),0) AS h1,
       COALESCE(BIT_XOR(CAST(CONCAT('0x',SUBSTR(sig,16,15)) AS INT64)),0) AS h2,
       COALESCE(BIT_XOR(CAST(CONCAT('0x',SUBSTR(sig,31,15)) AS INT64)),0) AS h3,
       COALESCE(BIT_XOR(CAST(CONCAT('0x',SUBSTR(sig,46,15)) AS INT64)),0) AS h4
FROM signatures
