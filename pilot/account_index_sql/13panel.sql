WITH counts AS (
 SELECT account, SUM(positions) AS positions,COUNT(*) AS refs
 FROM account_pilot_index GROUP BY account
)
SELECT a.*,c.positions,c.refs
FROM account_pilot_anchors a JOIN counts c USING(account)
ORDER BY published DESC,case_id
