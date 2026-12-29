CREATE TEMP TABLE corrected_hold_recheck AS
WITH measured AS (
 SELECT *,CASE WHEN ARRAY_LENGTH(names) NOT BETWEEN 1 AND 64 THEN 'unknown'
  WHEN ARRAY_LENGTH(names)=1 AND REGEXP_CONTAINS(names[OFFSET(0)],r'^[a-z ]+$')
   AND ARRAY_LENGTH(REGEXP_EXTRACT_ALL(names[OFFSET(0)],r'[a-z]{2,}'))>=2 THEN 'compatible'
  ELSE corrected_name_check(
   ARRAY(SELECT TO_JSON_STRING([n,n,NORMALIZE(n,NFD)]) FROM UNNEST(names) n),
   ARRAY(SELECT TO_JSON_STRING([n,n,NORMALIZE(n,NFD)]) FROM UNNEST(names) n),TRUE) END AS name_verdict
 FROM corrected_hold_changes
)
SELECT *,
 name_verdict='compatible' AND members=held_bylines AND missing_names=0 AND removed_positions>0
 AND remaining_repeated=0 AND remaining_repeated_names=0
 AND (NOT historic_repeated OR repeated_work_positions>0)
 AND NOT EXISTS (SELECT 1 FROM UNNEST(blockers) b WHERE b NOT IN (
     'incompatible_full_names','name_compatibility_unresolved','repeated_author_positions')) AS clear_hold
FROM measured
