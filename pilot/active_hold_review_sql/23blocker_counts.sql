SELECT blocker,COUNT(*) AS profiles,SUM(held_bylines) AS bylines
FROM hold_review_decisions d,UNNEST(d.blockers) blocker
GROUP BY blocker ORDER BY bylines DESC
