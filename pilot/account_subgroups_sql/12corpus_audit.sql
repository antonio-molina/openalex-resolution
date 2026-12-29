SELECT COUNT(*) AS positions,COUNTIF(corrected) AS corrected,COUNTIF(corrected AND account IS NOT NULL) AS correction_error,
 COUNTIF(state='grouped_on_hold') AS held,COUNTIF(state='grouped') AS grouped,
 COUNTIF(state='provisional') AS provisional,COUNTIF(ref IS NULL) AS missing_reference
FROM indexed_corpus
