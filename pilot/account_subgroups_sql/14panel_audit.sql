SELECT cohort,COUNT(*) AS accounts,COUNT(DISTINCT account) AS distinct_accounts,
 SUM(old_refs) AS old_profile_links,SUM(old_positions) AS old_postings
FROM subgroup_panel GROUP BY cohort ORDER BY cohort
