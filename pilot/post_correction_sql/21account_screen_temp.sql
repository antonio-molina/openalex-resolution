CREATE TEMP TABLE corrected_account_screen AS
SELECT *,CASE
 WHEN profiles<=1 THEN 'single_profile_account'
 WHEN profiles>64 OR positions>256 OR ARRAY_LENGTH(names)>64 THEN 'account_search_limit'
 WHEN explicit_positions>0 THEN 'explicit_account_hold'
 WHEN works<positions THEN 'account_repeated_on_work'
 WHEN missing_full_names>0 OR ARRAY_LENGTH(names)=0 THEN 'incomplete_account_name'
 WHEN ARRAY_LENGTH(names)=1 AND REGEXP_CONTAINS(names[OFFSET(0)],r'^[a-z ]+$') THEN 'compatible'
 ELSE corrected_name_check(
   ARRAY(SELECT TO_JSON_STRING([n,n,NORMALIZE(n,NFD)]) FROM UNNEST(names) n),
   ARRAY(SELECT TO_JSON_STRING([n,n,NORMALIZE(n,NFD)]) FROM UNNEST(names) n),TRUE)
 END AS decision
FROM corrected_account_frame
