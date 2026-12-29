CREATE TEMP TABLE p2_duplicate_guards AS
WITH histories AS (
 SELECT i.profile_ref,i.w,i.doi
 FROM p2_inventory i JOIN (SELECT DISTINCT profile_ref FROM p2_unique) p USING(profile_ref)
 WHERE i.profile_state='grouped'
), work_overlap AS (
 SELECT u.w,u.k,'work_already_in_profile' AS reason
 FROM p2_unique u JOIN histories h ON u.profile_ref=h.profile_ref AND u.w=h.w
 UNION DISTINCT
 SELECT u.w,u.k,'doi_already_in_profile'
 FROM p2_unique u JOIN histories h ON u.profile_ref=h.profile_ref AND u.doi=h.doi
), duplicate_proposals AS (
 SELECT w,k,'multiple_proposed_positions_per_work_or_doi' AS reason
 FROM p2_unique
 QUALIFY COUNT(*) OVER (PARTITION BY profile_ref,w)>1
      OR (doi IS NOT NULL AND COUNT(*) OVER (PARTITION BY profile_ref,doi)>1)
)
SELECT w,k,ARRAY_AGG(DISTINCT reason ORDER BY reason) AS reasons
FROM (SELECT * FROM work_overlap UNION ALL SELECT * FROM duplicate_proposals) GROUP BY w,k
