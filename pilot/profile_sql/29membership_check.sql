SELECT slice_end,code,COUNT(*) AS memberships,COUNT(DISTINCT ref) AS profiles
FROM group_members GROUP BY slice_end,code ORDER BY slice_end,code
