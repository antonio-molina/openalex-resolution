CREATE TEMP TABLE eq_account_draft AS
SELECT d.account,JSON_VALUE(c,'$.target') AS target,JSON_VALUE(c,'$.state') AS target_state,
 JSON_VALUE(r,'$.source') AS previous_ref,CAST(JSON_VALUE(r,'$.n') AS INT64) AS bylines,
 JSON_QUERY(r,'$.proof') AS proof,
 'The complete histories retain compatible full names and a shared effective ORCID on distinct works.' AS explanation
FROM eq_account_decisions d CROSS JOIN UNNEST(JSON_QUERY_ARRAY(d.decision,'$.clusters')) c
CROSS JOIN UNNEST(JSON_QUERY_ARRAY(c,'$.routes')) r
