SELECT affiliation_state,COUNT(*) AS claims
FROM `__DEST__.affiliation_decisions`
GROUP BY affiliation_state
ORDER BY affiliation_state
