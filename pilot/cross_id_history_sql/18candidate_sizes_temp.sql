CREATE TEMP TABLE xhist_candidate_sizes AS
WITH wanted AS (
 SELECT DISTINCT ref FROM xhist_candidate_refs,UNNEST(candidates) ref
)
SELECT c.ref,COUNT(*) AS bylines,COUNT(DISTINCT c.w) AS works,
 COUNTIF(c.state='grouped_on_hold' OR c.explicit_hold)>0 AS held,
 LOGICAL_AND(c.state='grouped') AS established
FROM xhist_corpus c JOIN wanted USING(ref)
GROUP BY c.ref
