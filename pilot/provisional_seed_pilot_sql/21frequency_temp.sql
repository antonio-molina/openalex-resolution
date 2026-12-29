CREATE TEMP TABLE team_frequencies AS
SELECT i.block,COUNT(*) AS n
FROM `__INVENTORY__` i
JOIN (SELECT DISTINCT block FROM exact_teams) b USING(block)
GROUP BY i.block
