CREATE TEMP TABLE ta_focal_team AS
WITH focal_works AS (SELECT DISTINCT w,ts FROM ta_panel WHERE NOT abbreviated),
 teams AS (
 SELECT w,ts,ARRAY_AGG(DISTINCT profile_ref ORDER BY profile_ref LIMIT 12) AS peers
 FROM `__FINAL__` JOIN focal_works USING(w,ts)
 WHERE state='grouped' GROUP BY w,ts
)
SELECT w,ts,a,b FROM teams,UNNEST(peers) a,UNNEST(peers) b WHERE a<b
