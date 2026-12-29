SELECT cohort,status,COUNT(*) AS accounts,SUM(refs) AS account_profile_links,SUM(positions) AS account_postings,
 SUM(history_positions) AS history_positions,MAX(history_positions) AS max_history,MAX(refs) AS max_refs,
 COUNTIF(established>0) AS with_established
FROM indexed_gate GROUP BY cohort,status ORDER BY cohort,status
