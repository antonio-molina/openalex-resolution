SELECT COUNT(*) AS directed_pairs,COUNT(DISTINCT source) AS source_profiles,
 COUNT(DISTINCT target) AS target_profiles,SUM(supporting_papers) AS separate_paper_support,
 COUNTIF(witnesses[OFFSET(0)].source_account IS NOT NULL AND witnesses[OFFSET(0)].evidence_account IS NOT NULL
 AND witnesses[OFFSET(0)].source_account!=witnesses[OFFSET(0)].evidence_account) AS event_account_disagreements
FROM ct_candidates
