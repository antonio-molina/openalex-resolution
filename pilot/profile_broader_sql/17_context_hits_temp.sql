CREATE TEMP TABLE bp_context_hits AS
WITH relevant AS (SELECT DISTINCT kind,token FROM bp_panel_keys),
 observed AS (
 SELECT f.w,f.k,f.ts,f.seed,key.kind,key.token
 FROM `__FEATURES__` f CROSS JOIN UNNEST(ARRAY_CONCAT(
  ARRAY(SELECT AS STRUCT 'affiliation' AS kind,x AS token FROM UNNEST(f.institutions) x WHERE x IS NOT NULL),
  ARRAY(SELECT AS STRUCT 'coauthor' AS kind,x AS token FROM UNNEST(f.coauthors) x WHERE x IS NOT NULL)
 )) key JOIN relevant r USING(kind,token)
), subject AS (
 SELECT p.*,ARRAY(SELECT DISTINCT x FROM UNNEST(REGEXP_EXTRACT_ALL(
   REGEXP_REPLACE(NORMALIZE_AND_CASEFOLD(p.block,NFKD),r'\p{M}',''),r'[\p{L}]{3,}')) x) AS tokens
 FROM bp_panel p
), names AS (
 SELECT p.w,p.k,p.ts,p.ref AS source,COALESCE(m.target,b.ref) AS target,
 b.w AS pw,b.k AS pk,b.ts AS pts,b.paper AS witness_paper,b.block AS witness_name,b.account AS witness_account,
 o.seed AS witness_seed,o.kind,
 CASE WHEN p.block=b.block AND ARRAY_LENGTH(REGEXP_EXTRACT_ALL(p.block,r'[\p{L}]{2,}'))>=2 THEN TRUE
   ELSE likely_name_guard(TO_JSON_STRING(STRUCT([p.block] AS a,[b.block] AS b)))='compatible' END AS compatible
 FROM bp_panel_keys q JOIN subject p USING(w,k,ts) JOIN observed o USING(kind,token)
 JOIN `__BASE__` b ON b.w=o.w AND b.k=o.k AND b.ts=o.ts
 LEFT JOIN `__MAP__` m ON m.source=b.ref
 JOIN `__PROFILES__` t ON t.ref=COALESCE(m.target,b.ref) AND t.state='grouped'
 WHERE p.ref!=t.ref AND p.w!=b.w AND p.paper!=b.paper AND b.block IS NOT NULL
 AND (p.block=b.block OR EXISTS(SELECT 1 FROM UNNEST(p.tokens) x WHERE x IN UNNEST(REGEXP_EXTRACT_ALL(
  REGEXP_REPLACE(NORMALIZE_AND_CASEFOLD(b.block,NFKD),r'\p{M}',''),r'[\p{L}]{3,}'))))
)
SELECT w,k,ts,source,target,pw,pk,pts,witness_paper,witness_name,witness_account,witness_seed,
 LOGICAL_OR(kind='affiliation') AS shared_aff,LOGICAL_OR(kind='coauthor') AS shared_team
FROM names WHERE compatible GROUP BY w,k,ts,source,target,pw,pk,pts,witness_paper,witness_name,witness_account,witness_seed
