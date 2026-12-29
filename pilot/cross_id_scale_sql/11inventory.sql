SELECT COUNT(*) AS positions, COUNTIF(state='provisional') AS provisional,
 COUNTIF(state='grouped_on_hold') AS held, COUNTIF(state='grouped') AS grouped,
 COUNTIF(corrected) AS corrected, COUNTIF(corrected AND account IS NOT NULL) AS correction_error,
 COUNTIF(state='provisional' AND account IS NULL AND NOT COALESCE(explicit_hold,FALSE)) AS pending_missing,
 COUNTIF(state='provisional' AND account IS NOT NULL) AS pending_with_account,
 COUNTIF(state='provisional' AND account IS NULL AND explicit_hold) AS provisional_explicit_hold
FROM `__CORPUS__`
