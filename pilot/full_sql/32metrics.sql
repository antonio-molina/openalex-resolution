WITH same_seed AS (
 SELECT proposed_account,seed,COUNT(*) n
 FROM assignments
 WHERE proposed_account IS NOT NULL AND seed IS NOT NULL
 GROUP BY 1,2
), group_stats AS (
 SELECT COUNT(*) AS group_count,SUM(n) positions,COUNTIF(distinct_seeds>1) cross_seed_groups,
 SUM(DIV(n*(n-1),2)) linked_pairs,
 SUM(DIV(n*(n-1),2)-DIV((n-missing_seeds)*(n-missing_seeds-1),2)) links_with_missing_seed,
 MAX(n) largest
 FROM eligible_groups
)
SELECT *, (SELECT SUM(DIV(n*(n-1),2)) FROM same_seed) linked_same_seed,
 linked_pairs-links_with_missing_seed-(SELECT SUM(DIV(n*(n-1),2)) FROM same_seed) linked_cross_seed,
 (SELECT COUNT(*) FROM account_positions) valid_positions,
 (SELECT COUNT(*) FROM account_flags) valid_accounts
FROM group_stats
