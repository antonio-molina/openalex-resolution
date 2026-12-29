CREATE TEMP TABLE os_byline_paper_checks AS
WITH available AS (
 SELECT i.*,h.target IS NOT NULL AS existing_paper,
  MAX(i.score) OVER(PARTITION BY i.target,i.paper) AS best_score
 FROM os_incoming i LEFT JOIN os_existing_papers h USING(target,paper)
), ranked AS (
 SELECT *,
 COUNTIF(score=best_score) OVER(PARTITION BY target,paper) AS best_count
 FROM available
)
SELECT *,CASE WHEN existing_paper THEN 'overlapping_paper_with_surviving_group'
 WHEN score<best_score OR best_count>1 THEN 'same_paper_collision_between_incoming_bylines'
 ELSE 'eligible' END AS paper_result
FROM ranked
