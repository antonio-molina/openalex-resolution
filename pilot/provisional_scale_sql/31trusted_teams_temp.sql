CREATE TEMP TABLE trusted_teams AS
WITH team AS (
 SELECT i.w,ARRAY_AGG(DISTINCT i.profile_ref ORDER BY i.profile_ref LIMIT 21) AS refs
 FROM inventory i JOIN profile_catalog p USING(profile_ref) JOIN current_works work USING(w)
 WHERE p.active AND p.n BETWEEN 2 AND 32 AND p.member_account=i.account AND i.profile_state='grouped' AND work.n<=20
 GROUP BY i.w HAVING COUNT(DISTINCT i.profile_ref)>=2
)
SELECT w,ref AS collaborator_1,other AS collaborator_2
FROM team CROSS JOIN UNNEST(refs) ref WITH OFFSET left_offset
CROSS JOIN UNNEST(refs) other WITH OFFSET right_offset
WHERE left_offset<right_offset
