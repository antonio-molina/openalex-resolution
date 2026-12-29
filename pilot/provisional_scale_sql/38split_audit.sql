SELECT reason_code,COUNT(*) AS profiles,SUM(positions) AS flagged_positions
FROM established_split_evidence GROUP BY reason_code ORDER BY reason_code
