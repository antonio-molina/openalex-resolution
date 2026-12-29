CREATE TEMP TABLE safe_accounts AS
WITH incomplete AS (
 SELECT DISTINCT a.account
 FROM account_blocks a CROSS JOIN UNNEST(a.names) target_name CROSS JOIN UNNEST(a.names) peer_name
 LEFT JOIN p2_compatible_names n USING(target_name,peer_name)
 WHERE a.n BETWEEN 1 AND 64 AND n.name_operation IS NULL
)
SELECT a.account FROM account_blocks a LEFT JOIN incomplete b USING(account)
WHERE a.n BETWEEN 1 AND 64 AND b.account IS NULL
