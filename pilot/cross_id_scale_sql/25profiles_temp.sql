CREATE TEMP TABLE xid_profiles AS
SELECT ref,COUNT(*) AS bylines,COUNT(DISTINCT w) AS works,
 COUNTIF(state='grouped_on_hold' OR explicit_hold)>0 AS held,
 LOGICAL_AND(state='grouped') AS established,
 COUNT(DISTINCT account)>1 AS conflicting_accounts
FROM xid_positions GROUP BY ref
