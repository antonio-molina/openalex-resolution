CREATE TEMP TABLE rule_teams AS
WITH rare AS (
 SELECT block,COUNT(*) AS frequency FROM rule_positions
 WHERE block IS NOT NULL AND ARRAY_LENGTH(REGEXP_EXTRACT_ALL(block,r'[\p{L}\p{Nl}\p{No}]{2,}'))>=2
 GROUP BY block HAVING COUNT(*)<=16
), works AS (SELECT DISTINCT w FROM rule_needed),
distinct_team AS (
 SELECT DISTINCT p.w,p.block,r.frequency
 FROM rule_positions p JOIN works USING(w) JOIN rare r USING(block)
 WHERE p.n<=30
)
SELECT w,ARRAY_AGG(STRUCT(block,frequency) ORDER BY block) AS team
FROM distinct_team GROUP BY w
