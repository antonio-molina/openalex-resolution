CREATE TEMP TABLE os_combined_retired AS
SELECT m.a AS source,COALESCE(a.target,m.b) AS target,
 IF(m.source_state='grouped','established_profile_merge','whole_provisional_merge') AS reason
FROM ar_y01 m LEFT JOIN os_retired a ON a.source=m.b
UNION ALL SELECT source,target,reason FROM os_retired
