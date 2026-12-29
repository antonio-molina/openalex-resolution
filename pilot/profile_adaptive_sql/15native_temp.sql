CREATE TEMP TABLE ar_native AS
WITH witnessed AS (
 SELECT a.ref AS a,h.ref AS b, a.kind,g.members,l,r,
   EXISTS(SELECT 1 FROM UNNEST(l.aff) x WHERE x IN UNNEST(r.aff)) AS shared_aff,
   EXISTS(SELECT 1 FROM UNNEST(l.team) x WHERE x IN UNNEST(r.team)) AS shared_team,
   IFNULL(l.subfield=r.subfield,FALSE) AS same_subfield,IFNULL(ABS(l.year-r.year)<=5,FALSE) AS close_years
 FROM ar_postings a JOIN ar_anchors g USING(kind,token) CROSS JOIN UNNEST(g.anchors) h
 CROSS JOIN UNNEST(a.witnesses) l CROSS JOIN UNNEST(h.witnesses) r
 WHERE a.ref!=h.ref AND l.w!=r.w AND l.paper!=r.paper
   AND (a.kind='orcid' AND g.members<=128 OR a.kind='seed' AND g.members<=60)
), rated AS (
 SELECT a,b,l,r,CASE WHEN kind='orcid' THEN 'shared_effective_orcid'
  WHEN shared_aff AND shared_team THEN 'seed_affiliation_and_coauthor'
  WHEN shared_team THEN 'seed_distinctive_coauthor'
  WHEN shared_aff THEN 'seed_shared_affiliation'
  ELSE 'seed_related_subfield_and_dates' END AS reason,
  CASE WHEN kind='orcid' THEN 100 WHEN shared_aff AND shared_team THEN 80 WHEN shared_team THEN 70
    WHEN shared_aff THEN 65 ELSE 48 END AS strength
 FROM witnessed WHERE kind='orcid' OR shared_aff OR shared_team OR (members<=18 AND same_subfield AND close_years)
)
SELECT a,b,'likely-match' AS strategy,reason,strength,
 l.w AS aw,l.k AS ak,l.ts AS ats,r.w AS bw,r.k AS bk,r.ts AS bts
FROM rated
QUALIFY ROW_NUMBER() OVER(PARTITION BY a,b ORDER BY strength DESC,l.w DESC,r.w DESC,l.k,r.k)=1
