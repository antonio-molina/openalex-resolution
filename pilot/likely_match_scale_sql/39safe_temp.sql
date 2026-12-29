CREATE TEMP TABLE lm_safe AS
SELECT r.* FROM lm_rooted r
LEFT JOIN lm_work_losers w USING(source)
LEFT JOIN lm_account_losers a USING(source)
WHERE w.source IS NULL AND a.source IS NULL
