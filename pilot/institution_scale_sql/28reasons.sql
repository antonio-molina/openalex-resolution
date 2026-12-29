SELECT reason,COUNT(*) AS claims,COUNTIF(proposal IS NOT NULL) AS proposals,
 COUNT(DISTINCT proposal) AS institutions
FROM affiliation_decisions GROUP BY reason ORDER BY reason
