CREATE TEMP TABLE indexed_postings AS
SELECT account,ref,ANY_VALUE(state) AS state,COUNT(*) AS positions,
 COUNTIF(explicit_hold OR repeated OR state='grouped_on_hold') AS guarded
FROM indexed_corpus WHERE account IS NOT NULL GROUP BY account,ref
