CREATE TEMP TABLE os_attachment_separation AS
WITH conflicts AS (
 SELECT a.source AS a,b.source AS b,a.target
 FROM os_separations s JOIN os_attachment_targets a ON a.source=s.a AND a.targets=1
 JOIN os_attachment_targets b ON b.source=s.b AND b.targets=1 AND a.target=b.target
)
SELECT a AS source,target FROM conflicts UNION DISTINCT SELECT b,target FROM conflicts
