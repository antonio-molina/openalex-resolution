CREATE TEMP TABLE institution_name_hits AS
WITH exact_hits AS (
 SELECT s.normalized,l.id,TRUE AS exact
 FROM affiliation_signals s JOIN institution_labels l ON s.normalized=l.label
), words AS (
 SELECT normalized,SPLIT(normalized,' ') AS tokens FROM affiliation_signals
), phrase_hits AS (
 SELECT s.normalized,l.id,FALSE AS exact
 FROM words s
 CROSS JOIN UNNEST(s.tokens) t WITH OFFSET pos
 JOIN institution_labels l ON l.anchor=CONCAT(t,' ',s.tokens[SAFE_OFFSET(pos+1)])
 WHERE STRPOS(CONCAT(' ',s.normalized,' '),CONCAT(' ',l.label,' '))>0
), matches AS (
 SELECT * FROM exact_hits UNION ALL SELECT * FROM phrase_hits
)
SELECT normalized,ARRAY_AGG(DISTINCT id ORDER BY id) AS named,
 IFNULL(ARRAY_AGG(DISTINCT IF(exact,id,NULL) IGNORE NULLS ORDER BY IF(exact,id,NULL)),[]) AS exact
FROM matches GROUP BY normalized
