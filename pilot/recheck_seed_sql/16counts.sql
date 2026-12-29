SELECT decision,COUNT(*) AS positions,COUNTIF(profile_ref!=final_ref) AS redirected
FROM seed_recheck_decisions GROUP BY decision ORDER BY positions DESC,decision
