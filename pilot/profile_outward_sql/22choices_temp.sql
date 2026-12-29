CREATE TEMP TABLE po_choices AS
WITH rival_claims AS (
 SELECT a.w,a.k,a.ts,a.target,p.ref AS rival,
 COUNT(DISTINCT IF(STARTS_WITH(q.kind,'context_'),p.paper,NULL)) AS context_papers,
 LOGICAL_OR(q.kind='account') AS account_support,
 LOGICAL_OR(STARTS_WITH(q.kind,'seed_')) AS seed_support
 FROM po_checked a JOIN po_postings q ON a.w=q.w AND a.k=q.k AND a.ts=q.ts
 JOIN po_postings p ON p.kind=q.kind AND p.token=q.token AND p.signal=q.signal
 LEFT JOIN po_anchors sampled ON sampled.ref=p.ref
 WHERE a.verdict='eligible' AND p.state='grouped' AND p.ref!=a.target AND sampled.ref IS NULL
   AND p.w!=q.w AND p.paper!=q.paper
   AND (p.account IS NULL OR q.account IS NULL OR p.account=q.account)
   AND likely_name_guard(TO_JSON_STRING(STRUCT([q.block] AS a,[p.block] AS b)))='compatible'
 GROUP BY a.w,a.k,a.ts,a.target,p.ref
), rivals AS (
 SELECT w,k,ts,target,COUNT(*) AS outsiders,LOGICAL_OR(account_support) AS account_rival
 FROM rival_claims WHERE account_support OR seed_support OR context_papers>=2 GROUP BY w,k,ts,target
), evaluated AS (
 SELECT a.*,
 CASE WHEN a.verdict!='eligible' THEN a.verdict
  WHEN r.outsiders>0 AND (a.rule!='same_effective_orcid' OR r.account_rival) THEN 'competing_established_outside_sample'
  ELSE 'eligible' END AS outcome
 FROM po_checked a LEFT JOIN rivals r USING(w,k,ts,target)
), ranked AS (
 SELECT w,k,ts,ANY_VALUE(source) AS source,MAX(candidate_count) AS candidates,MAX(supported_count) AS supported,
 ARRAY_AGG(STRUCT(target,rule,score,outcome,source_size,target_size,witnesses)
  ORDER BY (outcome='eligible') DESC, score DESC,target LIMIT 2) AS choices
 FROM evaluated GROUP BY w,k,ts
)
SELECT *,choices[OFFSET(0)] AS best,choices[SAFE_OFFSET(1)] AS runner,
 CASE WHEN supported>12 THEN 'shortlist_bound'
  WHEN choices[OFFSET(0)].outcome!='eligible' THEN choices[OFFSET(0)].outcome
  WHEN choices[SAFE_OFFSET(1)].outcome='eligible' AND choices[OFFSET(0)].score-choices[SAFE_OFFSET(1)].score<2
   THEN 'indistinguishable_sampled_candidates'
  ELSE 'eligible' END AS initial_result
FROM ranked
