SELECT status,eligibility_branch,COUNT(*) AS works,
 SUM(IFNULL(released_rows,0)) AS released_rows,
 SUM(IFNULL(released_positions,0)) AS released_positions
FROM classified
GROUP BY status,eligibility_branch
ORDER BY status,eligibility_branch
