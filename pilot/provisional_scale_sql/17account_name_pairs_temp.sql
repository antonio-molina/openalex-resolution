CREATE TEMP TABLE p2_name_pairs AS
SELECT DISTINCT target_name,peer_name FROM account_blocks
CROSS JOIN UNNEST(names) target_name CROSS JOIN UNNEST(names) peer_name
WHERE n BETWEEN 1 AND 64
