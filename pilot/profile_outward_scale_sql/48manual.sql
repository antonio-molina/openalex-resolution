WITH identity_map AS (
 SELECT p.ref AS source,COALESCE(m.target,p.ref) AS target FROM os_profiles p LEFT JOIN os_merges m ON m.source=p.ref
), collapsed AS (
 SELECT COUNTIF(a.target=b.target) AS same_profile
 FROM os_separations s JOIN identity_map a ON s.a=a.source JOIN identity_map b ON s.b=b.source
), moved AS (
 SELECT COUNT(*) AS joined FROM os_attachments a JOIN os_separations s ON a.source=s.a OR a.source=s.b
 JOIN identity_map r ON r.source=IF(s.a=a.source,s.b,s.a) AND r.target=a.target
), incoming AS (
 SELECT COUNT(*) AS joined FROM os_separations s JOIN os_attachments a ON a.source=s.a
 JOIN os_attachments b ON b.source=s.b AND a.target=b.target
)
SELECT same_profile+moved.joined+incoming.joined AS violated_separations FROM collapsed CROSS JOIN moved CROSS JOIN incoming
