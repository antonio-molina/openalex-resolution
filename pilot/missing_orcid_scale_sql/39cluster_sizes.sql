WITH counts AS (
 SELECT profile_ref,existing_group,COUNT(*) AS added_authorships
 FROM m_delta GROUP BY profile_ref,existing_group
)
SELECT existing_group,added_authorships,COUNT(*) AS profiles FROM counts
GROUP BY existing_group,added_authorships ORDER BY existing_group,added_authorships
