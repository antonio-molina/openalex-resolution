CREATE TEMP TABLE indexed_frame AS
SELECT account,COUNT(*) AS refs,SUM(positions) AS positions,COUNTIF(state='provisional') AS provisionals,
 COUNTIF(state='grouped') AS established,SUM(guarded) AS guarded
FROM indexed_postings GROUP BY account
