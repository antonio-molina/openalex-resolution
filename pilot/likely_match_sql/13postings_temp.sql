CREATE TEMP TABLE likely_postings AS
SELECT w,k,ts,ref,block,seed,account,paper,institutions,coauthors
FROM `__POSITIONS__`
WHERE seed IN (SELECT seed FROM likely_focal WHERE seed>0)
 OR account IN (SELECT account FROM likely_focal WHERE account IS NOT NULL)
 OR block IN (SELECT block FROM likely_focal WHERE block IS NOT NULL)
