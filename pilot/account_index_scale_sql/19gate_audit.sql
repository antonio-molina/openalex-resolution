SELECT status,COUNT(*) AS accounts,SUM(refs) AS account_profile_links,SUM(history_positions) AS history_positions,
 MAX(history_positions) AS max_history,MAX(refs) AS max_refs
FROM indexed_gate GROUP BY status ORDER BY status
