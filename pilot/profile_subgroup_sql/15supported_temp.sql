CREATE TEMP TABLE sub_supported AS
WITH members AS (
 SELECT g.survivor,p.w,p.k,p.ts,p.paper,p.account,
 p.seed=g.seed AND IF(g.kind='affiliation',g.signal IN UNNEST(p.institutions),g.signal IN UNNEST(p.coauthors)) AS witness
 FROM sub_groups g CROSS JOIN UNNEST(g.members) member JOIN sub_positions p ON p.ref=member
)
SELECT survivor,COUNT(*) AS bylines,COUNT(DISTINCT paper) AS papers,MAX(account) AS account,
 ARRAY_AGG(IF(witness,STRUCT(w,k,ts,paper),NULL) IGNORE NULLS ORDER BY IF(witness,ts,NULL) DESC,w,k LIMIT 256) AS witnesses
FROM members GROUP BY survivor
HAVING COUNT(DISTINCT w)=COUNT(*) AND COUNT(DISTINCT members.account)<=1 AND COUNT(DISTINCT paper)>=2
 AND COUNT(DISTINCT IF(witness,paper,NULL))>=2
