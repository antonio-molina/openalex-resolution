SELECT y AS publication_year,name_operation,decision,COUNT(*) AS positions,COUNTIF(profile_ref!=final_ref) AS redirected
FROM seed_recheck_decisions GROUP BY publication_year,name_operation,decision ORDER BY publication_year DESC,name_operation,decision
