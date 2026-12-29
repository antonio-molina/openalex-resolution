CREATE TEMP TABLE bp_named_routes AS
WITH hits AS (
 SELECT p.w,p.k,p.ts,p.ref AS source,t.ref AS target,b.w AS pw,b.k AS pk,b.ts AS pts,b.paper,
 b.block AS witness_name,b.account,
 CASE WHEN p.block=b.block AND ARRAY_LENGTH(REGEXP_EXTRACT_ALL(p.block,r'[\p{L}]{2,}'))>=2 THEN 'compatible'
 ELSE likely_name_guard(TO_JSON_STRING(STRUCT([p.block] AS a,[b.block] AS b))) END AS names
 FROM bp_named_snapshot p JOIN `__BASE__` b ON b.account=p.account AND b.w!=p.w AND b.paper!=p.paper AND b.block IS NOT NULL
 LEFT JOIN `__MAP__` m ON m.source=b.ref
 JOIN `__PROFILES__` t ON t.ref=COALESCE(m.target,b.ref) AND t.state='grouped'
 WHERE p.ref!=t.ref AND p.state='provisional'
), profiles AS (
 SELECT w,k,ts,source,target,COUNT(DISTINCT IF(names='compatible',paper,NULL)) AS account_papers,
 COUNTIF(names='conflict') AS incompatible_witnesses,COUNTIF(names='unknown') AS unknown_witnesses,
 ARRAY_AGG(STRUCT(pw,pk,pts,witness_name,account,names) ORDER BY (names='compatible') DESC,pw DESC,pk LIMIT 3) AS account_evidence
 FROM hits GROUP BY w,k,ts,source,target
), prior AS (
 SELECT n.w,n.k,n.ts,COALESCE(m.target,e.b) AS candidate_target,
 LOGICAL_OR(e.constraint_result='eligible') AS eligible
 FROM bp_named_snapshot n JOIN `__OLD_EDGES__` e ON e.best.aw=n.w AND e.best.ak=n.k AND e.best.ats=n.ts
 LEFT JOIN `__MAP__` m ON m.source=e.b GROUP BY n.w,n.k,n.ts,candidate_target
)
SELECT profiles.*,COUNT(*) OVER(PARTITION BY profiles.w,profiles.k,profiles.ts) AS all_candidates,
 ROW_NUMBER() OVER(PARTITION BY profiles.w,profiles.k,profiles.ts ORDER BY account_papers DESC,target) AS candidate_rank,
 CAST(NULL AS INT64) AS aff_papers,CAST(NULL AS INT64) AS coauthor_papers,
 CAST(NULL AS INT64) AS context_papers,FALSE AS related_subfield,FALSE AS dates_close,
 CAST(NULL AS ARRAY<STRUCT<pw INT64,pk INT64,pts TIMESTAMP,witness_name STRING,witness_account STRING,shared_aff BOOL,shared_team BOOL>>) AS context_evidence,
 IFNULL(prior.eligible,FALSE) AS baseline_retrieved
FROM profiles LEFT JOIN prior ON prior.w=profiles.w AND prior.k=profiles.k AND prior.ts=profiles.ts
 AND prior.candidate_target=profiles.target
QUALIFY candidate_rank<=12
