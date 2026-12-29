WITH counts AS (
 SELECT w,k,ts,COUNT(DISTINCT target) AS candidates FROM ta_candidates GROUP BY w,k,ts
)
SELECT p.profile_ref,p.w,p.k,p.ts,p.block,p.abbreviated,IFNULL(c.candidates,0) AS candidates
FROM ta_panel p LEFT JOIN counts c USING(w,k,ts)
