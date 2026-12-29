CREATE TEMP TABLE indexed_routes AS
SELECT d.account,JSON_VALUE(r,'$.source') AS source,JSON_VALUE(c,'$.target') AS target,
 JSON_VALUE(c,'$.state') AS target_state,INT64(r.n) AS bylines,INT64(c.target_n) AS target_bylines,
 JSON_VALUE(r,'$.proof.operation') AS name_operation,
 SAFE_CAST(JSON_VALUE(r,'$.proof.left.w') AS INT64) AS lw,INT64(r.proof.left.k) AS lk,
 SAFE_CAST(JSON_VALUE(r,'$.proof.left.ts') AS TIMESTAMP) AS lts,
 SAFE_CAST(JSON_VALUE(r,'$.proof.right.w') AS INT64) AS rw,INT64(r.proof.right.k) AS rk,
 SAFE_CAST(JSON_VALUE(r,'$.proof.right.ts') AS TIMESTAMP) AS rts
FROM indexed_decisions d CROSS JOIN UNNEST(JSON_QUERY_ARRAY(d.decision,'$.clusters')) c
CROSS JOIN UNNEST(JSON_QUERY_ARRAY(c,'$.routes')) r
