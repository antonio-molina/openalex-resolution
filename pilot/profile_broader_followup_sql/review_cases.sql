CREATE TEMP TABLE os_review_cases AS
WITH exact_add AS (
 SELECT 'positive' AS panel,'byline' AS kind,'profile_addition' AS outcome,t.source,t.target,t.witness_ref AS support_ref,
 STRUCT(t.w,t.k,t.ts) AS incoming,
 STRUCT(t.witnesses[SAFE_OFFSET(0)].w AS w,t.witnesses[SAFE_OFFSET(0)].k AS k,t.witnesses[SAFE_OFFSET(0)].ts AS ts) AS supporting,
 t.rule,t.explanation,t.score,p.n AS source_size,q.n AS target_size,
 q.account AS target_account,q.names AS target_names,d.retrieved_candidates,
 ROW_NUMBER() OVER(PARTITION BY t.rule ORDER BY FARM_FINGERPRINT(CONCAT(t.w,':',t.k)),t.w,t.k) AS pos
 FROM os_attachments t JOIN os_profiles p ON t.source=p.ref JOIN os_profiles q ON t.target=q.ref
 JOIN os_decisions d USING(w,k,ts,source)
), whole_add AS (
 SELECT 'positive' AS panel,'whole' AS kind,'whole_profile_merge' AS outcome,t.a AS source,t.b AS target,t.b AS support_ref,
 STRUCT(t.best.aw AS w,t.best.ak AS k,t.best.ats AS ts) AS incoming,
 STRUCT(t.best.bw AS w,t.best.bk AS k,t.best.bts AS ts) AS supporting,
 t.best.reason AS rule,t.explanation,t.score,t.source_n AS source_size,t.target_n AS target_size,
 q.account AS target_account,q.names AS target_names,1 AS retrieved_candidates,
 ROW_NUMBER() OVER(PARTITION BY t.strategy ORDER BY FARM_FINGERPRINT(CONCAT(t.a,t.b)),t.a,t.b) AS pos
 FROM ar_y01 t JOIN ar_p00 q ON t.b=q.ref
), exact_retained AS (
 SELECT 'retained' AS panel,'byline' AS kind,d.outcome,d.source,
 COALESCE(d.best.survivor,d.example.target) AS target,COALESCE(d.best.target,d.example.target) AS support_ref,
 STRUCT(d.w,d.k,d.ts) AS incoming,STRUCT(w.w AS w,w.k AS k,w.ts AS ts) AS supporting,
 d.example.rule,CAST(NULL AS STRING) AS explanation,COALESCE(d.best.score,d.example.score) AS score,
 p.n AS source_size,q.n AS target_size,q.account AS target_account,q.names AS target_names,d.retrieved_candidates,
 ROW_NUMBER() OVER(PARTITION BY d.outcome ORDER BY Farm_Fingerprint(CONCAT(d.w,':',d.k)),d.w,d.k) AS pos
 FROM os_decisions d JOIN os_profiles p ON p.ref=d.source
 LEFT JOIN os_profiles q ON q.ref=COALESCE(d.best.survivor,d.example.target)
 LEFT JOIN UNNEST([COALESCE(d.best.witnesses[SAFE_OFFSET(0)],d.example.witnesses[SAFE_OFFSET(0)])]) w ON TRUE
 WHERE d.outcome!='profile_addition'
), whole_declined AS (
 SELECT 'retained' AS panel,'whole' AS kind,
 CASE WHEN e.constraint_result!='eligible' THEN e.constraint_result
 WHEN r.a IS NULL THEN 'competing_route_or_unavailable_root' ELSE 'joint_profile_safeguard' END AS outcome,
 e.a AS source,e.b AS target,e.b AS support_ref,
 STRUCT(e.best.aw AS w,e.best.ak AS k,e.best.ats AS ts) AS incoming,
 STRUCT(e.best.bw AS w,e.best.bk AS k,e.best.bts AS ts) AS supporting,
 e.best.reason AS rule,CAST(NULL AS STRING) AS explanation,e.best.strength AS score,
 e.source_n AS source_size,e.target_n AS target_size,q.account AS target_account,q.names AS target_names,
 1 AS retrieved_candidates,
 ROW_NUMBER() OVER(PARTITION BY e.constraint_result,e.strategy ORDER BY FARM_FINGERPRINT(CONCAT(e.a,e.b)),e.a,e.b) AS pos
 FROM ar_e01 e JOIN ar_p00 q ON q.ref=e.b LEFT JOIN ar_r01 r ON r.a=e.a AND r.b=e.b
 LEFT JOIN ar_y01 t ON t.a=e.a AND t.b=e.b WHERE t.a IS NULL
)
SELECT * FROM exact_add QUALIFY ROW_NUMBER() OVER(ORDER BY pos,rule,incoming.w,incoming.k)<=50
UNION ALL SELECT * FROM whole_add QUALIFY ROW_NUMBER() OVER(ORDER BY pos,rule,source)<=50
UNION ALL SELECT * FROM exact_retained QUALIFY ROW_NUMBER() OVER(ORDER BY pos,outcome,incoming.w,incoming.k)<=50
UNION ALL SELECT * FROM whole_declined QUALIFY ROW_NUMBER() OVER(ORDER BY pos,outcome,source)<=50
