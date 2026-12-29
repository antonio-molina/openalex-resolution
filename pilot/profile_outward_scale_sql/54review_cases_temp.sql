CREATE TEMP TABLE os_review_cases AS
WITH additions_rank AS (
 SELECT 'positive' AS panel,'byline' AS kind,'profile_addition' AS outcome,a.source,a.target,a.witness_ref AS support_ref,
    STRUCT(a.w,a.k,a.ts) AS incoming,
    STRUCT(a.witnesses[SAFE_OFFSET(0)].w AS w,a.witnesses[SAFE_OFFSET(0)].k AS k,a.witnesses[SAFE_OFFSET(0)].ts AS ts) AS supporting,
    a.rule,a.explanation,a.score, p.n AS source_size,q.n AS target_size,
    q.account AS target_account,q.names AS target_names,d.retrieved_candidates,
    ROW_NUMBER() OVER(PARTITION BY a.rule,a.target!=a.witness_ref
       ORDER BY FARM_FINGERPRINT(CONCAT('audit-attachment:',a.w,':',a.k)),a.w,a.k) AS pos
 FROM os_attachments a JOIN os_profiles p ON a.source=p.ref JOIN os_established q ON a.target=q.ref
 JOIN os_decisions d USING(w,k,ts,source)
), additions AS (
 SELECT * FROM additions_rank QUALIFY ROW_NUMBER() OVER(ORDER BY pos,rule,incoming.w,incoming.k)<=60
), merges_rank AS (
 SELECT 'positive' AS panel,'merge' AS kind,'established_profile_merge' AS outcome,m.source,m.target,m.target AS support_ref,
   IF(m.source=m.a,STRUCT(m.witnesses[SAFE_OFFSET(0)].l.w AS w,m.witnesses[SAFE_OFFSET(0)].l.k AS k,m.witnesses[SAFE_OFFSET(0)].l.ts AS ts),
      STRUCT(m.witnesses[SAFE_OFFSET(0)].h.w AS w,m.witnesses[SAFE_OFFSET(0)].h.k AS k,m.witnesses[SAFE_OFFSET(0)].h.ts AS ts)) AS incoming,
   IF(m.target=m.a,STRUCT(m.witnesses[SAFE_OFFSET(0)].l.w AS w,m.witnesses[SAFE_OFFSET(0)].l.k AS k,m.witnesses[SAFE_OFFSET(0)].l.ts AS ts),
      STRUCT(m.witnesses[SAFE_OFFSET(0)].h.w AS w,m.witnesses[SAFE_OFFSET(0)].h.k AS k,m.witnesses[SAFE_OFFSET(0)].h.ts AS ts)) AS supporting,
   m.decision AS rule,m.explanation,GREATEST(m.recurring_aff,m.recurring_team) AS score,p.n AS source_size,q.n AS target_size,
   q.account AS target_account,q.names AS target_names,2 AS retrieved_candidates,
   ROW_NUMBER() OVER(PARTITION BY m.decision ORDER BY FARM_FINGERPRINT(CONCAT('audit-merge:',m.source)),m.source) AS pos
 FROM os_merges m JOIN os_profiles p ON p.ref=m.source JOIN os_established q ON q.ref=m.target
), merges AS (
 SELECT * FROM merges_rank QUALIFY ROW_NUMBER() OVER(ORDER BY pos,rule,source)<=40
), retained_rank AS (
 SELECT 'retained' AS panel,'byline' AS kind,d.outcome,d.source,
   COALESCE(d.best.survivor,d.example.target) AS target,COALESCE(d.best.target,d.example.target) AS support_ref,
   STRUCT(d.w,d.k,d.ts) AS incoming,
   STRUCT(w.w AS w,w.k AS k,w.ts AS ts) AS supporting,
   d.example.rule,CAST(NULL AS STRING) AS explanation,COALESCE(d.best.score,d.example.score) AS score,
   p.n AS source_size,q.n AS target_size,q.account AS target_account,q.names AS target_names,d.retrieved_candidates,
   ROW_NUMBER() OVER(PARTITION BY d.outcome ORDER BY
     FARM_FINGERPRINT(CONCAT('audit-retained:',d.w,':',d.k)),d.w,d.k) AS pos
 FROM os_decisions d JOIN os_profiles p ON p.ref=d.source
 LEFT JOIN os_profiles q ON q.ref=COALESCE(d.best.survivor,d.example.target)
 LEFT JOIN UNNEST([COALESCE(d.best.witnesses[SAFE_OFFSET(0)],d.example.witnesses[SAFE_OFFSET(0)])]) w ON TRUE
 WHERE d.outcome!='profile_addition'
), retained AS (
 SELECT * FROM retained_rank QUALIFY ROW_NUMBER() OVER(ORDER BY pos,outcome,incoming.w,incoming.k)<=65
), declined_rank AS (
 SELECT 'retained' AS panel,'merge' AS kind,CASE WHEN m.decision IN (
   'common_effective_orcid','recurring_affiliation_and_related_topics','recurring_distinctive_collaborators_and_related_topics'
   ) THEN 'supported_pair_not_selected_for_complete_group' ELSE m.decision END AS outcome,
 m.a AS source,m.b AS target,m.b AS support_ref,
 STRUCT(l.example.w AS w,l.example.k AS k,l.example.ts AS ts) AS incoming,
 STRUCT(r.example.w AS w,r.example.k AS k,r.example.ts AS ts) AS supporting,
 m.decision AS rule,CAST(NULL AS STRING) AS explanation,GREATEST(m.recurring_aff,m.recurring_team) AS score,
 l.n AS source_size,r.n AS target_size,r.account AS target_account,r.names AS target_names,2 AS retrieved_candidates,
 ROW_NUMBER() OVER(PARTITION BY m.decision ORDER BY FARM_FINGERPRINT(CONCAT('audit-pair:',m.a,':',m.b)),m.a,m.b) AS pos
 FROM os_merge_scores m JOIN os_profiles l ON l.ref=m.a JOIN os_profiles r ON r.ref=m.b
 LEFT JOIN os_merges a ON a.source=m.a LEFT JOIN os_merges b ON b.source=m.b
 WHERE COALESCE(a.target,m.a)!=COALESCE(b.target,m.b)
), declined AS (
 SELECT * FROM declined_rank QUALIFY ROW_NUMBER() OVER(ORDER BY pos,outcome,source,target)<=35
)
SELECT * FROM additions UNION ALL SELECT * FROM merges UNION ALL SELECT * FROM retained UNION ALL SELECT * FROM declined
