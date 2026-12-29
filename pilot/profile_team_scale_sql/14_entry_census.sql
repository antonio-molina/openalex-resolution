SELECT year,COUNT(*) AS eligible_team_bylines,COUNTIF(state='provisional') AS provisional_bylines,
 COUNTIF(state='provisional' AND account IS NULL) AS focal_bylines
FROM ct_mentions GROUP BY year ORDER BY year DESC
