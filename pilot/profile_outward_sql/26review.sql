WITH byline AS (
 SELECT DISTINCT w,k,ts,ref,block,account,doi,published,affs,teams FROM po_postings WHERE state='provisional'
), pool AS (
 SELECT j.*,b.account,b.doi,b.block,b.published,b.affs,b.teams,a.names AS anchor_names,a.account AS anchor_account,
   a.size_stratum,a.account_stratum,
   ROW_NUMBER() OVER(PARTITION BY j.outcome, b.account IS NULL,
    IF(j.outcome='newly_established',j.best.rule,NULL) ORDER BY FARM_FINGERPRINT(CONCAT('profile-outward-review:',j.w,':',j.k)),j.w,j.k) AS sample_rank
 FROM po_joint j JOIN byline b USING(w,k,ts)
 JOIN po_anchors a ON a.ref=j.best.target
), sampled AS (
 SELECT * FROM pool WHERE outcome='newly_established'
 QUALIFY ROW_NUMBER() OVER(ORDER BY sample_rank,account IS NOT NULL,best.rule,w,k)<=100
), rejected AS (
 SELECT * FROM pool WHERE outcome!='newly_established'
 QUALIFY ROW_NUMBER() OVER(ORDER BY sample_rank,account IS NOT NULL,outcome,w,k)<=100
), panel AS (
 SELECT * FROM sampled UNION ALL SELECT * FROM rejected
), recently AS (
 SELECT ref,ARRAY_AGG(STRUCT(w,k,ts,block,account,doi,published)
   ORDER BY published DESC,w DESC,k LIMIT 5) AS last_five
 FROM po_anchor_features GROUP BY ref
), witness AS (
 SELECT p.w,p.k,p.ts,ARRAY_AGG(STRUCT(a.w,a.k,a.ts,a.block,a.account,a.doi,a.published,w.aff,w.team)
   ORDER BY pos LIMIT 4) AS peers
 FROM panel p CROSS JOIN UNNEST(p.best.witnesses) w WITH OFFSET pos
 JOIN po_anchor_features a ON a.w=w.w AND a.k=w.k AND a.ts=w.ts
 GROUP BY p.w,p.k,p.ts
)
SELECT TO_JSON_STRING((SELECT AS STRUCT p.* EXCEPT(choices,affs,teams),r.last_five,pw.peers,
 q.last_five AS runner_works)) AS payload
FROM panel p JOIN recently r ON r.ref=p.best.target LEFT JOIN recently q ON q.ref=p.runner.target
LEFT JOIN witness pw ON p.w=pw.w AND p.k=pw.k AND p.ts=pw.ts
ORDER BY p.outcome,p.sample_rank,p.w,p.k
