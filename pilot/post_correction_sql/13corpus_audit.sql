SELECT COUNT(*) AS positions,COUNTIF(corrected) AS corrected,COUNTIF(corrected AND account IS NOT NULL) AS correction_error,
 COUNTIF(profile_state='grouped_on_hold') AS held,COUNTIF(profile_state='grouped') AS grouped,
 COUNTIF(profile_state='provisional') AS provisional,COUNTIF(profile_ref IS NULL) AS missing_reference
FROM corrected_corpus
