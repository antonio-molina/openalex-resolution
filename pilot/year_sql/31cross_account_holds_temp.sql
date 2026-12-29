CREATE TEMP TABLE cross_account_holds AS
WITH features AS (
 SELECT 'strict_name' AS kind,block AS cue,compact,2025 AS yr FROM account_positions WHERE block IS NOT NULL
 UNION ALL SELECT 'strict_name',block,compact,2026 FROM prior_accounts WHERE block IS NOT NULL
 UNION ALL SELECT 'openalex_seed',seed,compact,2025 FROM account_positions WHERE seed IS NOT NULL
 UNION ALL SELECT 'openalex_seed',seed,compact,2026 FROM prior_accounts WHERE seed IS NOT NULL
), grouped AS (
 SELECT kind,cue,COUNT(DISTINCT compact) all_accounts,
 COUNT(DISTINCT IF(yr=2025,compact,NULL)) accounts_2025,
 COUNT(DISTINCT IF(yr=2026,compact,NULL)) accounts_2026,
 COUNTIF(yr=2025) positions_2025,COUNTIF(yr=2026) positions_2026
 FROM features GROUP BY kind,cue
)
SELECT * FROM grouped WHERE all_accounts>1 AND accounts_2025>0 AND accounts_2026>0
