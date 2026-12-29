CREATE TEMP TABLE seed_recheck_existing_collisions AS
WITH eligible AS (SELECT w,k,doi,final_ref FROM seed_recheck_scope WHERE initial_status='eligible'),
current_work AS (
 SELECT DISTINCT profile_ref,w FROM seed_recheck_history
), current_doi AS (
 SELECT DISTINCT profile_ref,doi FROM seed_recheck_history WHERE doi IS NOT NULL
)
SELECT 'work_already_in_survivor' AS blocker,d.w,d.k
FROM eligible d JOIN current_work h ON d.final_ref=h.profile_ref AND d.w=h.w
UNION ALL
SELECT 'doi_already_in_survivor',d.w,d.k
FROM eligible d JOIN current_doi h ON d.final_ref=h.profile_ref AND d.doi=h.doi
