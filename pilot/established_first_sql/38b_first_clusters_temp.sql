CREATE TEMP TABLE first_attachment_clusters AS
SELECT TO_JSON_STRING(members) AS group_key,priority,members,0 AS iteration
FROM first_attachment_groups WHERE decision='supported'
