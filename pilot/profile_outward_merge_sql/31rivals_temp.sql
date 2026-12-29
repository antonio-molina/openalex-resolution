CREATE TEMP TABLE po_merge_rivals AS
SELECT a.w,a.k,a.ts,a.source,a.target,p.ref AS rival,
 COUNT(DISTINCT IF(STARTS_WITH(q.kind,'context_'),p.paper,NULL)) AS context_papers,
 LOGICAL_OR(q.kind='account') AS account_support,
 LOGICAL_OR(STARTS_WITH(q.kind,'seed_')) AS seed_support
FROM po_checked a JOIN po_postings q ON a.w=q.w AND a.k=q.k AND a.ts=q.ts
JOIN po_postings p ON p.kind=q.kind AND p.token=q.token AND p.signal=q.signal
WHERE a.verdict='eligible' AND p.state='grouped' AND p.ref!=a.target
 AND p.w!=q.w AND p.paper!=q.paper
 AND likely_name_guard(TO_JSON_STRING(STRUCT([q.block] AS a,[p.block] AS b)))='compatible'
GROUP BY a.w,a.k,a.ts,a.source,a.target,p.ref
HAVING account_support OR seed_support OR context_papers>=2
