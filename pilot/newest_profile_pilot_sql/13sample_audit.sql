SELECT stratum,COUNT(*) AS cases,MIN(published) AS oldest,MAX(published) AS newest,
 COUNT(DISTINCT profile_ref) AS profiles,COUNTIF(account IS NOT NULL) AS account_bylines
FROM missed_pilot_sample GROUP BY stratum ORDER BY stratum
