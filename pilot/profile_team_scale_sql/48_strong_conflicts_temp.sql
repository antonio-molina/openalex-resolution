CREATE TEMP TABLE ct_strong_conflicts AS
WITH supported AS (
 SELECT c.* EXCEPT(witnesses),
 ARRAY(SELECT x FROM UNNEST(l.institutions) x WHERE x IN UNNEST(r.institutions) ORDER BY x) AS institutions,
 l.topic AS l_topic,r.topic AS r_topic,l.subfield,l.year AS l_year,r.year AS r_year,w.*,ARRAY_LENGTH(w.common) AS peers
 FROM ct_conflict_observations c CROSS JOIN UNNEST(witnesses) w
 JOIN ct_conflict_context l ON (l.w,l.k,l.ts)=(w.w,w.k,w.ts)
 JOIN ct_conflict_context r ON (r.w,r.k,r.ts)=(w.qw,w.qk,w.qts)
 WHERE l.subfield=r.subfield AND ARRAY_LENGTH(w.common)>=2
)
SELECT * FROM supported WHERE ARRAY_LENGTH(institutions)>0
QUALIFY ROW_NUMBER() OVER(PARTITION BY LEAST(a,b),GREATEST(a,b)
 ORDER BY peers DESC,l_topic=r_topic DESC,GREATEST(l_year,r_year) DESC,w,k,qw,qk,origin)=1
