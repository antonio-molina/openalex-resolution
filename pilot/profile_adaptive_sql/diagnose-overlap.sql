WITH refs AS (
 SELECT a AS ref,b AS target FROM ar_r__R__
 UNION ALL SELECT DISTINCT b,b FROM ar_r__R__
), papers AS (
 SELECT r.target,r.ref,b.w,b.paper
 FROM ar_base b LEFT JOIN ar_m__P__ m ON m.source=b.ref
 JOIN refs r ON r.ref=COALESCE(m.target,b.ref)
), collisions AS (
 SELECT target,paper FROM papers GROUP BY target,paper HAVING COUNT(*)>1
), same_work AS (
 SELECT target,paper,w FROM papers GROUP BY target,paper,w HAVING COUNT(DISTINCT ref)>1
), classes AS (
 SELECT r.ref AS source,LOGICAL_OR(overlap.w IS NOT NULL) AS has_same_work_position,
  LOGICAL_OR(overlap.w IS NULL) AS has_other_work_same_paper
 FROM papers r JOIN collisions c USING(target,paper) LEFT JOIN same_work overlap USING(target,paper,w)
 JOIN ar_x__R__ x ON x.source=r.ref AND x.classification='paper_overlap'
 GROUP BY r.ref
)
SELECT has_same_work_position,has_other_work_same_paper,COUNT(*) AS distinct_sources
FROM classes GROUP BY 1,2 ORDER BY distinct_sources DESC
