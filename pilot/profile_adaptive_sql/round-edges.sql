CREATE TEMP TABLE ar_e__R__ AS
WITH remapped AS (
 SELECT COALESCE(a.target,e.a) AS a,COALESCE(b.target,e.b) AS b,
   e.* EXCEPT(a,b)
 FROM ar_evidence e LEFT JOIN ar_m__P__ a ON a.source=e.a LEFT JOIN ar_m__P__ b ON b.source=e.b
), both AS (
 SELECT * FROM remapped WHERE a!=b
 UNION ALL
 SELECT b,a,strategy,reason,strength,bw,bk,bts,aw,ak,ats FROM remapped WHERE a!=b
), pair AS (
 SELECT a,b,ARRAY_AGG(STRUCT(strategy,reason,strength,aw,ak,ats,bw,bk,bts)
   ORDER BY strength DESC,(strategy='outward matching') DESC,aw DESC,bw DESC,ak,bk LIMIT 1)[OFFSET(0)] AS best,
   LEAST(3,COUNT(DISTINCT IF(strength>=58,aw,NULL))) AS evidence_papers
 FROM both GROUP BY a,b
), assessed AS (
 SELECT e.*,a.state AS source_state,b.state AS target_state,a.n AS source_n,b.n AS target_n,
 a.account AS source_account,b.account AS target_account,
 (a.aliases=1 AND b.aliases=1 AND a.names[SAFE_OFFSET(0)]=b.names[SAFE_OFFSET(0)]) AS same_name,
 CASE WHEN a.state='grouped_on_hold' OR b.state='grouped_on_hold' THEN 'active_hold'
  WHEN a.account IS NOT NULL AND b.account IS NOT NULL AND a.account!=b.account THEN 'conflicting_effective_orcid'
  WHEN NOT a.unique_papers OR NOT b.unique_papers THEN 'prior_paper_overlap'
  WHEN a.aliases NOT BETWEEN 1 AND 16 OR b.aliases NOT BETWEEN 1 AND 16 THEN 'name_history_bound'
  WHEN a.state='grouped' AND b.state='grouped' AND e.best.strength<70 THEN 'established_weak_evidence'
  WHEN a.aliases=1 AND b.aliases=1 AND a.names[SAFE_OFFSET(0)]=b.names[SAFE_OFFSET(0)] THEN 'eligible'
  WHEN likely_name_guard(TO_JSON_STRING(STRUCT(a.names AS a,b.names AS b)))='compatible' THEN 'eligible'
  ELSE 'incompatible_or_unconfirmed_names' END AS constraint_result
 FROM pair e JOIN ar_p__P__ a ON a.ref=e.a JOIN ar_p__P__ b ON b.ref=e.b
 WHERE (b.state='grouped' AND a.state!='grouped') OR (a.state=b.state AND
  ((b.account IS NOT NULL AND a.account IS NULL) OR ((a.account IS NULL)=(b.account IS NULL)
    AND (b.n>a.n OR (b.n=a.n AND b.ref<a.ref)))))
)
SELECT *,CASE WHEN source_state='provisional' AND target_state='grouped' AND best.strategy!='outward matching'
 THEN 'established-first retrieval' ELSE best.strategy END AS strategy
FROM assessed
