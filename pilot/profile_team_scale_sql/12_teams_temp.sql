CREATE TEMP TABLE ct_teams AS
SELECT w,ts,ARRAY_AGG(DISTINCT t.collaborator ORDER BY t.collaborator LIMIT 12) AS peers
FROM `__FINAL__` p JOIN ct_collaborators t USING(profile_ref)
GROUP BY w,ts
HAVING COUNT(DISTINCT t.collaborator)>=2
