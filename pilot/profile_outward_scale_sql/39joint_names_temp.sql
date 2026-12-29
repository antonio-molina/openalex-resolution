CREATE TEMP TABLE os_joint_names AS
WITH names AS (
 SELECT t.target,alias
 FROM os_attachment_targets t JOIN os_profiles q ON q.ref=t.source
 LEFT JOIN os_attachment_work_blocks x ON x.source=t.source AND x.target=t.target
 LEFT JOIN os_joint_accounts a ON a.target=t.target
 LEFT JOIN os_attachment_separation s ON s.source=t.source AND s.target=t.target
 CROSS JOIN UNNEST(q.names) alias WHERE t.targets=1 AND x.source IS NULL AND a.target IS NULL AND s.source IS NULL
 UNION ALL
 SELECT p.ref AS target,alias
 FROM os_established p JOIN (SELECT DISTINCT target FROM os_attachment_targets WHERE targets=1) t ON t.target=p.ref
 CROSS JOIN UNNEST(p.names) alias
), clustered AS (
 SELECT target,ARRAY_AGG(DISTINCT alias ORDER BY alias LIMIT 33) AS forms,COUNT(DISTINCT alias) AS name_count
 FROM names GROUP BY target
)
SELECT target FROM clustered
WHERE CASE WHEN name_count=1 THEN FALSE
 WHEN name_count>32 THEN TRUE
 ELSE likely_name_guard(TO_JSON_STRING(STRUCT(forms AS a,forms AS b)))!='compatible' END
