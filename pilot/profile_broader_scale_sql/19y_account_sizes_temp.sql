CREATE TEMP TABLE os_account_sizes AS
SELECT account,COUNT(DISTINCT ref) AS profiles,COUNT(*) AS aliases
FROM os_account_aliases GROUP BY account
