CREATE TEMP TABLE sub_collisions AS
WITH incoming AS (
 SELECT m.ref AS target,g.survivor,p.w,p.paper
 FROM sub_matches m JOIN sub_groups g USING(survivor) CROSS JOIN UNNEST(g.members) member
 JOIN sub_positions p ON p.ref=member
), targets AS (
 SELECT DISTINCT target FROM incoming
), overlap AS (
 SELECT i.survivor
 FROM incoming i JOIN sub_positions p ON p.ref=i.target AND (p.w=i.w OR p.paper=i.paper)
), duplicates AS (
 SELECT target,paper FROM incoming GROUP BY target,paper HAVING COUNT(*)>1
), accounts AS (
 SELECT m.ref,MAX(a.account) AS anchor_account,
 COUNT(DISTINCT r.account) AS incoming_accounts,MIN(r.account) AS incoming_account,COUNT(*) AS attachment_groups
 FROM sub_matches m JOIN sub_supported r USING(survivor) JOIN sub_profiles a ON a.ref=m.ref GROUP BY m.ref
)
SELECT DISTINCT survivor FROM (
 SELECT survivor FROM overlap
 UNION ALL SELECT incoming.survivor FROM incoming JOIN duplicates USING(target,paper)
 UNION ALL SELECT m.survivor FROM sub_matches m JOIN accounts a ON a.ref=m.ref
 WHERE a.attachment_groups>=64 OR a.incoming_accounts>1
 OR (a.incoming_account IS NOT NULL AND a.anchor_account IS NOT NULL AND a.incoming_account!=a.anchor_account)
)
