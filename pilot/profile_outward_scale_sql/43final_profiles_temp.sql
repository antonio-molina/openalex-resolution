CREATE TEMP TABLE os_final_profiles AS
SELECT profile_ref AS ref,COUNT(*) AS n,COUNT(DISTINCT w) AS works,COUNT(DISTINCT paper) AS papers,
 COUNT(DISTINCT account) AS account_count,ANY_VALUE(state) AS state,COUNT(DISTINCT state) AS states,
 COUNTIF(input_ref!=profile_ref) AS changed
FROM os_final GROUP BY profile_ref
