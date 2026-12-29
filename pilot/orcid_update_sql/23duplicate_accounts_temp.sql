CREATE TEMP TABLE update_duplicate_accounts AS
SELECT compact
FROM rule_positions p JOIN work_scope s USING(w) JOIN rule_accounts a USING(compact)
GROUP BY compact,s.doi HAVING COUNT(*)>1
