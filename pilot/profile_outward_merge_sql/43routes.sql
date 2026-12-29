WITH subjects AS (
 SELECT r.w,r.k,r.ts,r.source,r.target,LOGICAL_OR(r.direct) AS direct
 FROM po_merge_candidate_routes r JOIN po_merge_cohorts c USING(source)
 GROUP BY r.w,r.k,r.ts,r.source,r.target
)
SELECT TO_JSON_STRING(STRUCT(x.w,x.k,x.ts,x.source,x.target,x.direct,h.block,h.account,h.doi,
                            j.outcome AS prior_outcome,j.best.target AS prior_target,
                            a.rule AS attachment_rule,a.witnesses AS attachment_witnesses)) AS payload
FROM subjects x JOIN po_merge_history h ON h.ref=x.source AND h.w=x.w AND h.k=x.k AND h.ts=x.ts
JOIN po_joint j ON j.w=x.w AND j.k=x.k AND j.ts=x.ts
LEFT JOIN po_checked a ON a.w=x.w AND a.k=x.k AND a.ts=x.ts AND a.source=x.source
 AND a.target=x.target AND a.verdict='eligible'
ORDER BY x.source,x.w,x.k,x.target
