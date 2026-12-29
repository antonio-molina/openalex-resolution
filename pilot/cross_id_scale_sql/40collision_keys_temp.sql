CREATE TEMP TABLE xid_collision_keys AS
SELECT profile_ref,kind,key
FROM xid_proposals CROSS JOIN UNNEST([
 STRUCT('work' AS kind,CAST(w AS STRING) AS key),
 STRUCT('doi',doi)
])
WHERE key IS NOT NULL GROUP BY profile_ref,kind,key HAVING COUNT(*)>1
