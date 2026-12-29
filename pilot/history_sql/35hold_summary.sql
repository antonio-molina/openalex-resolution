SELECT origin_year,COUNT(*) AS flagged_groups,COUNTIF(name_or_work_conflict) AS name_or_work_conflict,
 COUNTIF(cross_year_doi) AS cross_year_doi,COUNTIF(reviewed_2025_flag) AS reviewed_2025_flag,
 COUNTIF(multiple_orcid_hold) AS multiple_orcid_hold,SUM(accepted_positions) AS wrongly_accepted
FROM anchor_review GROUP BY origin_year ORDER BY origin_year
