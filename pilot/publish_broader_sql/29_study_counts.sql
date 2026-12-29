SELECT account,affiliation,collaborator,openalex_id,two_name_tokens,
 COUNT(*) AS profiles,SUM(bylines) AS bylines,COUNTIF(bylines=1) AS singleton_profiles
FROM bp_study_signals GROUP BY 1,2,3,4,5 ORDER BY profiles DESC
