WITH selected AS (
 SELECT block,accounts,positions,works FROM name_account_holds
 ORDER BY FARM_FINGERPRINT(block),block LIMIT 30
)
SELECT s.block,s.accounts,s.positions,s.works,
 ARRAY_AGG(STRUCT(p.compact,p.id,p.ts,p.k,p.seed) ORDER BY p.compact,p.id,p.k LIMIT 12) examples
FROM selected s JOIN account_positions p USING(block)
GROUP BY 1,2,3,4 ORDER BY 1
