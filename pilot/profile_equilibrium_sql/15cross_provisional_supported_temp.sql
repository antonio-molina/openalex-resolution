CREATE TEMP TABLE eq_cross_supported AS
SELECT g.survivor,COUNT(*) AS positions,COUNT(DISTINCT p.paper) AS papers
FROM eq_cross_groups g CROSS JOIN UNNEST(members) member JOIN `__POSITIONS__` p ON p.ref=member
GROUP BY g.survivor
HAVING COUNT(*)=COUNT(DISTINCT p.w) AND COUNT(*)=COUNT(DISTINCT p.paper) AND COUNTIF(p.account IS NOT NULL)=0
 AND COUNTIF(p.held OR p.repeated OR p.state!='provisional')=0
