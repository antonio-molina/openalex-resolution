CREATE TEMP TABLE established_delta AS
WITH blocked_duplicates AS (
 SELECT c.*,i.previous_ref FROM established_candidates c JOIN inventory i USING(w,k,ts)
 LEFT JOIN established_rejections r USING(w,k) WHERE r.w IS NULL
), sizes AS (
 SELECT previous_ref,COUNT(*) AS n FROM inventory WHERE profile_state='provisional' GROUP BY previous_ref
), unsafe AS (
 SELECT d.previous_ref FROM blocked_duplicates d JOIN sizes s USING(previous_ref)
 GROUP BY d.previous_ref HAVING COUNT(*)=MAX(s.n) AND COUNT(DISTINCT d.profile_ref)>1
)
SELECT d.* EXCEPT(previous_ref) FROM blocked_duplicates d LEFT JOIN unsafe u USING(previous_ref) WHERE u.previous_ref IS NULL
