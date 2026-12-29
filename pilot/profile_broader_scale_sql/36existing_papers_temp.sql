CREATE TEMP TABLE os_existing_papers AS
WITH destinations AS (
 SELECT DISTINCT target FROM os_incoming
), members AS (
 SELECT target AS ref,target FROM destinations UNION ALL
 SELECT m.source,m.target FROM os_merges m JOIN destinations d USING(target)
)
SELECT DISTINCT m.target,c.paper FROM members m JOIN os_core c USING(ref)
