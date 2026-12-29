CREATE TEMP TABLE corrected_account_frame AS
SELECT account,COUNT(*) AS positions,COUNT(DISTINCT profile_ref) AS profiles,
 COUNT(DISTINCT w) AS works,COUNTIF(explicit_hold) AS explicit_positions,
 ARRAY_AGG(DISTINCT profile_ref ORDER BY profile_ref LIMIT 65) AS refs,
 ARRAY_AGG(DISTINCT block IGNORE NULLS ORDER BY block LIMIT 65) AS names,
 COUNTIF(NOT full_name OR block IS NULL) AS missing_full_names
FROM corrected_corpus WHERE account IS NOT NULL GROUP BY account
HAVING COUNT(DISTINCT profile_ref)>1 OR COUNTIF(profile_state='grouped_on_hold')>0
