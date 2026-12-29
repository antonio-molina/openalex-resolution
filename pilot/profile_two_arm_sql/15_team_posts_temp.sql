CREATE TEMP TABLE ta_team_posts AS
WITH wanted AS (SELECT a AS profile_ref FROM ta_focal_team UNION DISTINCT SELECT b FROM ta_focal_team),
 posts AS (
 SELECT DISTINCT p.profile_ref,p.w,p.ts FROM `__FINAL__` p JOIN wanted USING(profile_ref)
)
SELECT * FROM posts QUALIFY COUNT(*) OVER(PARTITION BY profile_ref)<=180
