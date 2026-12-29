CREATE TEMP TABLE os_retired AS
WITH fully_attached AS (
 SELECT a.source,ANY_VALUE(a.target) AS target,COUNT(*) AS n,COUNT(DISTINCT target) AS targets
 FROM os_attachments a GROUP BY source
)
SELECT source,target,'established_profile_merge' AS reason FROM os_merges
UNION ALL
SELECT f.source,f.target,'fully_attached_provisional' AS reason
FROM fully_attached f JOIN os_profiles p ON p.ref=f.source
WHERE f.n=p.n AND f.targets=1 AND p.state='provisional'
