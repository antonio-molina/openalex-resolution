CREATE TEMP TABLE ar_x__R__ AS
WITH refs AS (
 SELECT a AS ref,b AS target,score FROM ar_r__R__
 UNION ALL SELECT DISTINCT b,b,1000 FROM ar_r__R__
), papers AS (
 SELECT r.target,r.ref,r.score,b.paper
 FROM ar_base b LEFT JOIN ar_m__P__ m ON m.source=b.ref
 JOIN refs r ON r.ref=COALESCE(m.target,b.ref)
), paper_collision AS (
 SELECT ref AS source,'paper_overlap' AS classification FROM papers
 QUALIFY ref!=FIRST_VALUE(ref) OVER(PARTITION BY target,paper ORDER BY score DESC,ref)
), separation AS (
 SELECT COALESCE(a.target,m.a) AS a,COALESCE(b.target,m.b) AS b
 FROM ar_manual m LEFT JOIN ar_m__P__ a ON a.source=m.a
 LEFT JOIN ar_m__P__ b ON b.source=m.b
), mapped_separation AS (
 SELECT s.a,s.b,ra.b AS ta,rb.b AS tb
 FROM separation s LEFT JOIN ar_r__R__ ra ON ra.a=s.a
 LEFT JOIN ar_r__R__ rb ON rb.a=s.b
 WHERE COALESCE(ra.b,s.a)=COALESCE(rb.b,s.b)
)
SELECT DISTINCT * FROM paper_collision
UNION DISTINCT SELECT a,'verified_separation' FROM mapped_separation WHERE ta IS NOT NULL
UNION DISTINCT SELECT b,'verified_separation' FROM mapped_separation WHERE tb IS NOT NULL
