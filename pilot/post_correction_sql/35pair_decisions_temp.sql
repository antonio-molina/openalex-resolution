CREATE TEMP TABLE corrected_pair_decisions AS
SELECT * EXCEPT(a_names,b_names,initial),CASE
 WHEN initial!='check_names' THEN initial
 WHEN ARRAY_LENGTH(a_names)=1 AND ARRAY_LENGTH(b_names)=1 AND a_names[OFFSET(0)]=b_names[OFFSET(0)]
   AND REGEXP_CONTAINS(a_names[OFFSET(0)],r'^[a-z ]+$')
   AND ARRAY_LENGTH(REGEXP_EXTRACT_ALL(a_names[OFFSET(0)],r'[a-z]{2,}'))>=2 THEN 'compatible'
 ELSE corrected_name_check(
   ARRAY(SELECT TO_JSON_STRING([n,n,NORMALIZE(n,NFD)]) FROM UNNEST(a_names) n),
   ARRAY(SELECT TO_JSON_STRING([n,n,NORMALIZE(n,NFD)]) FROM UNNEST(b_names) n),priority=2)
 END AS decision
FROM corrected_pair_screen
