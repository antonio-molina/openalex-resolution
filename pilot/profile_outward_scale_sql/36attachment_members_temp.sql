CREATE TEMP TABLE os_attachment_members AS
WITH refs AS (
 SELECT source AS ref,target,'incoming' AS side FROM os_attachment_targets WHERE targets=1
 UNION ALL SELECT target AS ref,target,'existing' AS side
 FROM (SELECT DISTINCT target FROM os_attachment_targets WHERE targets=1)
 UNION ALL SELECT m.source AS ref,m.target,'existing' AS side
 FROM os_merges m JOIN (SELECT DISTINCT target FROM os_attachment_targets WHERE targets=1) t USING(target)
)
SELECT r.target,r.side,p.ref,p.w,p.k,p.ts,p.paper
FROM refs r JOIN os_core p USING(ref)
