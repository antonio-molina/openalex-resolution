SELECT COUNT(*) AS positions, COUNTIF(state='provisional') AS provisional,
 COUNTIF(state='grouped_on_hold') AS held, COUNTIF(state='grouped') AS grouped,
 COUNTIF(corrected) AS corrected, COUNTIF(corrected AND account IS NOT NULL) AS correction_error
FROM xhist_corpus
