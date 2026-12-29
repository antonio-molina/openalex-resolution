CREATE TEMP TABLE bp_account_hits AS
WITH hits AS (
 SELECT p.w,p.k,p.ts,p.ref AS source,t.ref AS target,b.w AS pw,b.k AS pk,b.ts AS pts,b.paper,
 b.block AS witness_name,b.account,
 CASE WHEN p.block=b.block AND ARRAY_LENGTH(REGEXP_EXTRACT_ALL(p.block,r'[\p{L}]{2,}'))>=2 THEN 'compatible'
 ELSE likely_name_guard(TO_JSON_STRING(STRUCT([p.block] AS a,[b.block] AS b))) END AS names
 FROM bp_panel p JOIN `__BASE__` b ON b.account=p.account AND b.w!=p.w AND b.paper!=p.paper AND b.block IS NOT NULL
 LEFT JOIN `__MAP__` m ON m.source=b.ref
 JOIN `__PROFILES__` t ON t.ref=COALESCE(m.target,b.ref) AND t.state='grouped'
 WHERE p.ref!=t.ref AND p.account IS NOT NULL
)
SELECT w,k,ts,source,target,COUNT(DISTINCT IF(names='compatible',paper,NULL)) AS matching_papers,
 COUNTIF(names='conflict') AS incompatible_witnesses,COUNTIF(names='unknown') AS unknown_witnesses,
 ARRAY_AGG(STRUCT(pw,pk,pts,witness_name,account,names) ORDER BY (names='compatible') DESC,pw DESC,pk LIMIT 3) AS evidence
FROM hits GROUP BY w,k,ts,source,target
