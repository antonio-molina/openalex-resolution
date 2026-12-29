CREATE TEMP TABLE doi_counts AS
WITH evidence AS (
 SELECT compact,doi,FALSE AS published FROM account_positions
 UNION ALL SELECT compact,doi,TRUE FROM prior_accounts
)
SELECT compact,doi,COUNTIF(NOT published) AS older_count,COUNTIF(published) AS published_count
FROM evidence GROUP BY compact,doi
HAVING older_count>1 OR (older_count>0 AND published_count>0)
