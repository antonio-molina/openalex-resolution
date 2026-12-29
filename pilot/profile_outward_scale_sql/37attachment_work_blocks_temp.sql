CREATE TEMP TABLE os_attachment_work_blocks AS
WITH paper_conflicts AS (
 SELECT target,paper FROM os_attachment_members GROUP BY target,paper
 HAVING COUNT(*)>1 AND COUNTIF(side='incoming')>0
)
SELECT DISTINCT m.ref AS source,m.target
FROM os_attachment_members m JOIN paper_conflicts p USING(target,paper)
WHERE m.side='incoming'
