CREATE TEMP TABLE hold_review_work_keys AS
WITH focal AS (
 SELECT c.profile_ref,c.w,c.k,c.ts,c.y,c.doi,c.raw_name,'member' AS role
 FROM hold_current c JOIN hold_review_selection s USING(profile_ref) WHERE c.member
 QUALIFY ROW_NUMBER() OVER(PARTITION BY profile_ref ORDER BY y DESC,w DESC,k)<=8
), witnesses AS (
 SELECT s.profile_ref,c.w,c.k,c.ts,c.y,c.doi,c.raw_name,'name_witness' AS role
 FROM hold_review_selection s CROSS JOIN UNNEST([s.left_witness,s.right_witness]) v
 JOIN hold_current c ON c.profile_ref=s.profile_ref AND c.w=v.w AND c.k=v.k AND c.ts=v.ts
 WHERE v.origin='current_works_raw'
)
SELECT * FROM focal UNION DISTINCT SELECT * FROM witnesses
