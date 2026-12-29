CREATE TEMP TABLE rule_teams AS
WITH rare AS (
 SELECT block FROM rule_positions WHERE block IS NOT NULL
 GROUP BY block HAVING COUNT(*)<=16 AND ARRAY_LENGTH(REGEXP_EXTRACT_ALL(block,r'[\p{L}\p{Nl}\p{No}]{2,}'))>=2
), work_ids AS (SELECT DISTINCT w FROM rule_needed)
SELECT w,ARRAY_AGG(DISTINCT SHA256(p.block)) AS team
FROM rule_positions p JOIN work_ids USING(w) JOIN rare r ON r.block=p.block
WHERE p.n<=30
GROUP BY w
