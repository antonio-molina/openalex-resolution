CREATE TEMP TABLE lm_archived_edges AS
WITH mapped AS (
 SELECT COALESCE(a.profile_ref,b.source) AS source,COALESCE(t.profile_ref,c.target) AS target,c
 FROM `__OLD_CHOICES__` b CROSS JOIN UNNEST(b.choices) c
 LEFT JOIN lm_remap a ON b.source=a.previous_ref
 LEFT JOIN lm_remap t ON c.target=t.previous_ref
), supported AS (
 SELECT m.source,m.target,
  ARRAY_AGG(c ORDER BY c.score DESC,c.same_account DESC,c.team DESC,c.witness.l.w,c.witness.r.w LIMIT 1)[OFFSET(0)] AS best,
  LEAST(2,GREATEST(0,LEAST(COUNT(DISTINCT c.witness.l.paper),COUNT(DISTINCT c.witness.r.paper))-1)) AS corroboration
 FROM mapped m JOIN lm_focus f ON f.ref=m.source
 WHERE m.source!=m.target GROUP BY m.source,m.target
)
SELECT * FROM supported
QUALIFY ROW_NUMBER() OVER(PARTITION BY source ORDER BY best.score+corroboration DESC,best.target_n DESC,target)<=6
