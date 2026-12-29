CREATE TEMP TABLE joint_flags AS
WITH joined AS (
 SELECT id,block,compact,doi,2025 AS yr FROM account_positions
 UNION ALL SELECT id,block,compact,doi,2026 AS yr FROM prior_accounts
)
SELECT compact,COUNT(*) n,COUNT(DISTINCT block) names,COUNTIF(block IS NULL) missing_names,
 COUNT(*)>COUNT(DISTINCT id) repeated_work,COUNTIF(yr=2025) earlier_positions,COUNTIF(yr=2026) prior_positions
FROM joined GROUP BY compact
