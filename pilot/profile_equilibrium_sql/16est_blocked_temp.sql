CREATE TEMP TABLE eq_est_blocked AS
WITH incoming AS (
 SELECT q.previous_ref,q.target,a.w,a.paper
 FROM eq_est_unique q JOIN `__POSITIONS__` a ON a.ref=q.previous_ref
), overlap AS (
 SELECT DISTINCT i.target
 FROM incoming i JOIN `__POSITIONS__` b ON b.ref=i.target AND (i.w=b.w OR i.paper=b.paper)
), joint AS (
 SELECT target FROM incoming GROUP BY target,paper HAVING COUNT(*)>1
)
SELECT DISTINCT target FROM (SELECT target FROM overlap UNION ALL SELECT target FROM joint)
