CREATE TEMP TABLE missed_pilot_members AS
WITH counts AS (
 SELECT case_id,COUNT(DISTINCT ref) AS n,SUM(witnesses) AS n_witness
 FROM (SELECT case_id,ref,COUNT(*) AS witnesses FROM missed_pilot_witnesses GROUP BY case_id,ref)
 GROUP BY case_id
), wanted AS (
 SELECT DISTINCT w.ref FROM missed_pilot_witnesses w JOIN counts USING(case_id)
 WHERE n<=32 AND n_witness<=512
 UNION DISTINCT SELECT profile_ref FROM missed_pilot_sample
 UNION DISTINCT
 SELECT DISTINCT COALESCE(r.survivor,a.established_ref)
 FROM missed_pilot_sample s JOIN `__OPTIONS__` a ON s.profile_ref=a.provisional_ref
 LEFT JOIN `__BASE__.profile_merge_routes` r ON r.previous_ref=a.established_ref
 WHERE s.stratum='tied_established'
), current_members AS (
 SELECT c.*,COALESCE(r.survivor,c.profile_ref) AS ref
 FROM `__CORPUS__` c LEFT JOIN `__BASE__.profile_merge_routes` r ON r.previous_ref=c.profile_ref
)
SELECT c.*,g.profile_state AS current_state,g.profile_ref IS NULL AS missing_profile,
 COUNT(*) OVER(PARTITION BY c.ref) AS profile_size
FROM current_members c JOIN wanted w USING(ref)
LEFT JOIN `__BASE__.group_profiles` g ON g.profile_ref=c.ref
LEFT JOIN (SELECT DISTINCT w,k FROM missed_pilot_sample) p ON p.w=c.w AND p.k=c.k
QUALIFY ROW_NUMBER() OVER(PARTITION BY ref ORDER BY (p.w IS NOT NULL) DESC,ts DESC,c.w DESC,c.k)<=65
