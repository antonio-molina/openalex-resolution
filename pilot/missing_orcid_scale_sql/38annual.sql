SELECT y AS publication_year,COUNTIF(existing_group) AS attached,COUNTIF(NOT existing_group) AS clustered,
       COUNT(DISTINCT IF(existing_group,profile_ref,NULL)) AS touched_profiles,
       COUNT(DISTINCT IF(NOT existing_group,profile_ref,NULL)) AS new_profiles_represented
FROM m_delta GROUP BY y ORDER BY y DESC
