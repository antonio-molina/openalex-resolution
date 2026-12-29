CREATE TEMP TABLE eq_blocked AS
WITH incoming AS (
 SELECT c.previous_ref,c.target,p.w,p.paper,p.account
 FROM eq_unique c JOIN `__POSITIONS__` p ON p.ref=c.previous_ref
), overlap AS (
 SELECT i.previous_ref
 FROM incoming i JOIN `__POSITIONS__` p ON p.ref=i.target AND (p.w=i.w OR p.paper=i.paper)
), collisions AS (
 SELECT target,paper FROM incoming GROUP BY target,paper HAVING COUNT(*)>1
), accounts AS (
 SELECT c.target,MAX(tp.account) AS target_account,MIN(sp.account) AS incoming_account,
  COUNT(DISTINCT sp.account) AS distinct_incoming_accounts,COUNT(*) AS attachments
 FROM eq_unique c JOIN sub_profiles sp ON sp.ref=c.previous_ref
 JOIN sub_profiles tp ON tp.ref=c.target GROUP BY c.target
)
SELECT DISTINCT previous_ref FROM (
 SELECT previous_ref FROM overlap
 UNION ALL SELECT previous_ref FROM eq_saturated
 UNION ALL SELECT i.previous_ref FROM incoming i JOIN collisions USING(target,paper)
 UNION ALL SELECT c.previous_ref FROM eq_unique c JOIN accounts a USING(target)
 WHERE a.distinct_incoming_accounts>1 OR a.attachments>=64
 OR (a.incoming_account IS NOT NULL AND a.target_account IS NOT NULL AND a.incoming_account!=a.target_account)
)
