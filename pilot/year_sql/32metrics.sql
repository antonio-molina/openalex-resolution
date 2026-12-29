SELECT status,COUNT(*) AS group_count,SUM(n) positions,
 COUNTIF(distinct_seeds>1) groups_multiple_2025_seeds,
 SUM(DIV(n*(n-1),2)) within_2025_pairs,SUM(n*n_2026) cross_year_pairs,
 SUM(n_2026) published_members_touched,MAX(n) largest_2025_group,
 (SELECT COUNT(*) FROM account_positions) valid_positions,
 (SELECT COUNT(DISTINCT compact) FROM account_positions) valid_accounts
FROM eligible_groups GROUP BY status ORDER BY status
