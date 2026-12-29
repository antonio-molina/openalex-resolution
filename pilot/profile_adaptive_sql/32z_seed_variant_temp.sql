CREATE TEMP TABLE ar_variant_evidence AS
WITH signals AS (
 SELECT a.ref AS a,h.ref AS b,l,r,g.refs,
 EXISTS(SELECT 1 FROM UNNEST(l.aff) x WHERE x IN UNNEST(r.aff)) AS aff,
 EXISTS(SELECT 1 FROM UNNEST(l.team) x WHERE x IN UNNEST(r.team)) AS team,
 IFNULL(l.subfield=r.subfield,FALSE) AS field,IFNULL(ABS(l.year-r.year)<=5,FALSE) AS years
 FROM ar_variant_members a JOIN ar_variant_anchors g USING(seed) CROSS JOIN UNNEST(g.anchors) h
 CROSS JOIN UNNEST(a.witnesses) l CROSS JOIN UNNEST(h.witnesses) r
 WHERE a.ref!=h.ref AND l.w!=r.w AND l.paper!=r.paper AND l.block!=r.block
), eligible AS (
 SELECT *,CASE WHEN aff AND team THEN 'seed_name_variant_affiliation_and_distinctive_coauthor'
  WHEN team THEN 'seed_name_variant_and_distinctive_coauthor'
  ELSE 'seed_name_variant_affiliation_and_related_subfield' END AS reason,
 CASE WHEN aff AND team THEN 79 WHEN team THEN 72 ELSE 64 END AS strength
 FROM signals WHERE (aff AND team) OR (team AND (refs<=12 OR field))
    OR (aff AND field AND years AND refs<=18)
)
SELECT a,b,'likely-match' AS strategy,reason,strength,l.w AS aw,l.k AS ak,l.ts AS ats,r.w AS bw,r.k AS bk,r.ts AS bts
FROM eligible
QUALIFY ROW_NUMBER() OVER(PARTITION BY a,b ORDER BY strength DESC,l.w DESC,r.w DESC,l.k,r.k)=1
