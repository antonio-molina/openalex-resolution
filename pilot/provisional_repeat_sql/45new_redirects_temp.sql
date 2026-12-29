CREATE TEMP TABLE new_redirects AS
WITH moved AS (
 SELECT DISTINCT previous_ref FROM draft_index WHERE previous_ref!=profile_ref
)
SELECT d.previous_ref,ANY_VALUE(d.profile_ref) AS profile_ref,COUNT(*) AS moved_bylines
FROM moved m JOIN draft_index d USING(previous_ref)
GROUP BY d.previous_ref HAVING COUNT(DISTINCT d.profile_ref)=1 AND LOGICAL_AND(d.previous_ref!=d.profile_ref)
