WITH post AS (
 SELECT COUNT(*) AS profiles,SUM(n) AS bylines,COUNTIF(state='provisional') AS provisional,
 SUM(IF(state='provisional',n,0)) AS provisional_bylines,COUNTIF(state='grouped') AS established
 FROM ar_p__R__
), moves AS (
 SELECT COUNT(*) AS retired,COUNTIF(source_state='provisional') AS retired_provisional,
 COUNTIF(source_state='grouped') AS retired_established,IFNULL(SUM(IF(source_state='provisional' AND target_state='grouped',source_n,0)),0) AS established_bylines,
 COUNTIF(explanation IS NULL) AS missing_explanation FROM ar_y__R__
), redirects AS (
 SELECT COUNT(*) AS mapped, COUNT(DISTINCT m.source) AS unique_sources,
 COUNTIF(m.source=m.target OR p.ref IS NULL OR q.ref IS NOT NULL) AS invalid
 FROM ar_m__R__ m LEFT JOIN ar_p__R__ p ON p.ref=m.target LEFT JOIN ar_p__R__ q ON q.ref=m.source
)
SELECT * FROM post CROSS JOIN moves CROSS JOIN redirects
