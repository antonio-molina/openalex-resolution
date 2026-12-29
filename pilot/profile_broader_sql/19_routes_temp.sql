CREATE TEMP TABLE bp_routes AS
WITH context AS (
 SELECT c.w,c.k,c.ts,c.source,c.target,
 COUNT(DISTINCT IF(c.shared_aff,c.witness_paper,NULL)) AS aff_papers,
 COUNT(DISTINCT IF(c.shared_team,c.witness_paper,NULL)) AS coauthor_papers,
 COUNT(DISTINCT c.witness_paper) AS context_papers,
 LOGICAL_OR(IFNULL(l.subfield=h.subfield,FALSE)) AS related_subfield,
 LOGICAL_OR(IFNULL(ABS(l.year-h.year)<=8,FALSE)) AS dates_close,
 LOGICAL_OR(c.witness_seed=l.seed AND l.seed>0) AS same_seed,
 ARRAY_AGG(STRUCT(c.pw,c.pk,c.pts,c.witness_name,c.witness_account,c.shared_aff,c.shared_team)
  ORDER BY (c.shared_aff AND c.shared_team) DESC,c.shared_team DESC,
  IFNULL(l.subfield=h.subfield,FALSE) DESC,c.pw DESC,c.pk LIMIT 5) AS evidence
 FROM bp_context_hits c JOIN bp_panel l USING(w,k,ts)
 LEFT JOIN `__WORKS__` h ON h.w=c.pw AND h.ts=c.pts
 GROUP BY c.w,c.k,c.ts,c.source,c.target
), prior AS (
 SELECT p.w,p.k,p.ts,p.ref AS source,COALESCE(m.target,e.b) AS target,
 LOGICAL_OR(e.constraint_result='eligible') AS eligible
 FROM bp_panel p JOIN `__OLD_EDGES__` e ON e.best.aw=p.w AND e.best.ak=p.k AND e.best.ats=p.ts
 LEFT JOIN `__MAP__` m ON m.source=e.b
 GROUP BY p.w,p.k,p.ts,p.ref,target
), candidates AS (
 SELECT COALESCE(c.w,a.w) AS w,COALESCE(c.k,a.k) AS k,COALESCE(c.ts,a.ts) AS ts,
 COALESCE(c.source,a.source) AS source,COALESCE(c.target,a.target) AS target,
 c.aff_papers,c.coauthor_papers,c.context_papers,c.related_subfield,c.dates_close,c.same_seed,
 c.evidence AS context_evidence,a.matching_papers AS account_papers,
 a.incompatible_witnesses,a.unknown_witnesses,a.evidence AS account_evidence
 FROM context c FULL OUTER JOIN bp_account_hits a USING(w,k,ts,source,target)
)
SELECT c.*,IFNULL(p.eligible,FALSE) AS baseline_retrieved
FROM candidates c LEFT JOIN prior p USING(w,k,ts,source,target)
