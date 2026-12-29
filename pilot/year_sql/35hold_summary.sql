SELECT kind,COUNT(*) collision_blocks,SUM(positions_2025) positions_2025,SUM(positions_2026) positions_2026,
 MAX(all_accounts) largest, SUM(DIV(all_accounts*(all_accounts-1),2)) all_account_pairs
FROM cross_account_holds GROUP BY kind ORDER BY kind
