CREATE TEMP TABLE corrected_internal_name_verdicts AS
SELECT profile_ref,corrected_name_check(
 ARRAY(SELECT TO_JSON_STRING([n,n,NORMALIZE(n,NFD)]) FROM UNNEST(names) n),
 ARRAY(SELECT TO_JSON_STRING([n,n,NORMALIZE(n,NFD)]) FROM UNNEST(names) n),FALSE) AS verdict
FROM corrected_profile_evidence WHERE ARRAY_LENGTH(names) BETWEEN 2 AND 64
