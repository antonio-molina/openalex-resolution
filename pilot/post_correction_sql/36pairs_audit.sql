SELECT rule,decision,COUNT(*) AS pairs FROM corrected_pair_decisions
GROUP BY rule,decision ORDER BY rule,pairs DESC
