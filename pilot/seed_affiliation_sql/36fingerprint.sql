WITH signatures AS (
 SELECT TO_HEX(SHA256(TO_JSON_STRING(STRUCT(
    w,k,FORMAT_TIMESTAMP('%Y-%m-%dT%H:%M:%E6SZ',ts,'UTC') AS ts,seed,previous_profile_ref,profile_ref,
    target_name,peer_name,witness.w AS peer_work_num,witness.k AS peer_author_offset,
    FORMAT_TIMESTAMP('%Y-%m-%dT%H:%M:%E6SZ',witness.ts,'UTC') AS peer_ts,
    name_operation,affiliation_offset,witness.affiliation_offset AS peer_affiliation_offset,
    TO_HEX(affiliation_key) AS affiliation_key,reason_code,explanation)))) AS sig
 FROM p2_delta
)
SELECT COUNT(*) AS n,
       BIT_XOR(CAST(CONCAT('0x',SUBSTR(sig,1,15)) AS INT64)) AS h1,
       BIT_XOR(CAST(CONCAT('0x',SUBSTR(sig,16,15)) AS INT64)) AS h2,
       BIT_XOR(CAST(CONCAT('0x',SUBSTR(sig,31,15)) AS INT64)) AS h3,
       BIT_XOR(CAST(CONCAT('0x',SUBSTR(sig,46,15)) AS INT64)) AS h4
FROM signatures
