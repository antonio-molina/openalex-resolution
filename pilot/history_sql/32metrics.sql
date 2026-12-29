SELECT status,COUNT(*) AS group_count,SUM(n) AS positions,MAX(n) AS largest_group,
 SUM(IFNULL(members_2025,0)) AS existing_2025_members,
 SUM(IFNULL(members_2026,0)) AS existing_2026_members
FROM eligible_groups GROUP BY status ORDER BY status
