CREATE TEMP TABLE lm_edge_conflicts AS
WITH proposed AS (
 SELECT b.source,p.target
 FROM lm_best b CROSS JOIN UNNEST(b.choices) p
), focus AS (
 SELECT a.source,a.target,p.w,p.k FROM proposed a JOIN lm_positions p ON p.ref=a.source
)
SELECT DISTINCT a.source,a.target
FROM focus a JOIN lm_positions p ON p.ref=a.target AND p.w=a.w AND p.k!=a.k
