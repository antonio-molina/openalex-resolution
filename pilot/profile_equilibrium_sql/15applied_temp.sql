CREATE TEMP TABLE eq_applied AS
SELECT p.* REPLACE(COALESCE(r.target,p.ref) AS ref,
  IF(r.established,'grouped',p.state) AS state)
FROM `__POSITIONS__` p LEFT JOIN eq_routes r ON r.previous_ref=p.ref
