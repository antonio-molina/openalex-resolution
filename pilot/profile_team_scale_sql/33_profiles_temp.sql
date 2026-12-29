CREATE TEMP TABLE ct_profiles AS
SELECT profile_ref,ANY_VALUE(state) AS state,COUNT(*) AS n,COUNT(DISTINCT w) AS works,
 COUNT(DISTINCT paper) AS papers,COUNT(DISTINCT account) AS account_count,MAX(account) AS account,
 LOGICAL_OR(held OR state='grouped_on_hold') AS held,COUNT(DISTINCT block) AS name_count,
 ARRAY_AGG(DISTINCT block IGNORE NULLS ORDER BY block LIMIT 17) AS names
FROM ct_histories GROUP BY profile_ref
