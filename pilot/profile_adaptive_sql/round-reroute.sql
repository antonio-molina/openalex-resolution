CREATE TEMP TABLE ar_r__R__ AS
WITH choices AS (
 SELECT e.*,best.strength+evidence_papers-IF(d.source IS NOT NULL AND best.strength<100,6,0) AS score,
  ROW_NUMBER() OVER(PARTITION BY a ORDER BY
   best.strength+evidence_papers-IF(d.source IS NOT NULL AND best.strength<100,6,0) DESC,
   (target_state='grouped') DESC,(strategy='__PRIMARY__') DESC,target_n DESC,b) AS seq
 FROM ar_e__R__ e LEFT JOIN ar_d__P__ d ON d.source=e.a AND d.target=e.b
 WHERE constraint_result='eligible'
), listed AS (
 SELECT *, LEAD(score) OVER(PARTITION BY a ORDER BY seq) AS rival_score,
   LEAD(b) OVER(PARTITION BY a ORDER BY seq) AS rival
 FROM choices
), selected AS (
 SELECT * FROM listed WHERE seq=1 AND (rival IS NULL OR score>rival_score
  OR (best.strength=100 AND source_account IS NOT NULL)
  OR (same_name AND best.reason IN ('seed_affiliation_and_coauthor','seed_distinctive_coauthor','seed_shared_affiliation')))
), available_roots AS (
 SELECT c.*,s.score AS preferred_score,
 ROW_NUMBER() OVER(PARTITION BY c.a ORDER BY c.seq) AS root_choice
 FROM listed c JOIN selected s ON s.a=c.a
 LEFT JOIN selected t ON t.a=c.b
 WHERE t.a IS NULL AND (c.seq=1 OR
    (c.same_name AND c.best.strength>=65 AND c.score>=s.score-5 AND
     (NOT (s.target_state='grouped') OR c.target_state='grouped') AND
     (s.best.strength<100 OR c.best.strength=100)))
), ranked AS (
 SELECT s.* EXCEPT(preferred_score,root_choice),
 ROW_NUMBER() OVER(PARTITION BY s.b ORDER BY s.score DESC,s.source_n DESC,s.a) AS target_load
 FROM available_roots s WHERE s.root_choice=1
)
SELECT * FROM ranked WHERE target_load<=128
