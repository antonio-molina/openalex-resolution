CREATE TEMP TABLE m_teams AS
WITH rare AS (
 SELECT block FROM rule_positions WHERE block IS NOT NULL
 GROUP BY block HAVING COUNT(*)<=16 AND ARRAY_LENGTH(REGEXP_EXTRACT_ALL(block,r'[\p{L}]{2,}'))>=2
 AND NOT REGEXP_CONTAINS(block,r'(^|[^\p{L}\p{N}_])(consortium|committee|collaboration|study group|investigators|task force|network|working group)([^\p{L}\p{N}_]|$)')
), postings AS (
 SELECT p.w,ARRAY_AGG(DISTINCT p.block ORDER BY p.block) AS names
 FROM rule_positions p JOIN rare USING(block) WHERE p.n<=30 GROUP BY p.w
)
SELECT i.w,i.k,i.block,i.role,i.doi,peer
FROM m_inventory i JOIN postings p USING(w), UNNEST(p.names) peer
WHERE i.gate='eligible' AND i.block!=peer
