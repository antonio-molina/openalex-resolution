SELECT decision,reason_code,release_hold,COUNT(*) AS profiles,SUM(held_bylines) AS bylines
FROM hold_review_decisions GROUP BY decision,reason_code,release_hold ORDER BY release_hold DESC,bylines DESC
