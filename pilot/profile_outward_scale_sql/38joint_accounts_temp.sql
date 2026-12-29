CREATE TEMP TABLE os_joint_accounts AS
SELECT t.target
FROM os_attachment_targets t JOIN os_profiles q ON q.ref=t.source JOIN os_established p ON p.ref=t.target
LEFT JOIN os_attachment_work_blocks x USING(source,target)
LEFT JOIN os_attachment_separation s USING(source,target)
WHERE t.targets=1 AND x.source IS NULL AND s.source IS NULL
GROUP BY t.target HAVING COUNT(DISTINCT q.account)>1 OR
 (MAX(p.account) IS NOT NULL AND COUNTIF(q.account IS NOT NULL AND q.account!=p.account)>0)
