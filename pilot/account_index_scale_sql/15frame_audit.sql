SELECT CASE
 WHEN provisionals=0 THEN 'no_provisional_profile'
 WHEN refs=1 THEN 'single_live_profile'
 WHEN refs>128 OR positions>1024 THEN 'account_bound'
 WHEN guarded>0 THEN 'known_account_posting_guard'
 ELSE 'eligible_for_complete_history'
 END AS cohort,
 COUNT(*) AS accounts,SUM(refs) AS account_profile_links,SUM(positions) AS postings,
 SUM(provisionals) AS provisional_profile_links,
 COUNTIF(established>0) AS accounts_with_established,
 MAX(refs) AS max_refs,MAX(positions) AS max_postings
FROM indexed_frame GROUP BY cohort ORDER BY cohort
