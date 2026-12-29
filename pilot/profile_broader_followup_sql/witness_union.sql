CREATE TEMP TABLE ar_proofs AS
SELECT e.a,e.b,e.strategy,e.reason,e.strength,e.aw,e.ak,e.ats,e.bw,e.bk,e.bts
FROM (
 SELECT * FROM `__ADAPTIVE_EDGES__` UNION ALL SELECT * FROM `__ADAPTIVE_CROSS__`
 UNION ALL SELECT * FROM `__ADAPTIVE_VARIANTS__`
) e
UNION ALL
SELECT r.source,r.target,'broader retrieval',r.rule,
 CASE WHEN r.account_hit THEN 100 WHEN r.seed_hit THEN 72 ELSE 58 END,
 r.w,r.k,r.ts,h.w,h.k,h.ts
FROM ar_retrieval r CROSS JOIN UNNEST(r.witnesses) h
UNION ALL
SELECT m.a,m.b,'outward matching',m.decision,
 CASE WHEN m.decision='common_effective_orcid' THEN 100 ELSE 77 END,
 h.l.w,h.l.k,h.l.ts,h.h.w,h.h.k,h.h.ts
FROM os_merge_scores m CROSS JOIN UNNEST(m.witnesses) h
WHERE m.decision IN ('common_effective_orcid','recurring_affiliation_and_related_topics',
                     'recurring_distinctive_collaborators_and_related_topics')
