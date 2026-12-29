CREATE TEMP TABLE po_features AS
WITH wanted AS (
 SELECT ARRAY_AGG(DISTINCT IF(kind='account',token,NULL) IGNORE NULLS) AS accounts,
 ARRAY_AGG(DISTINCT IF(STARTS_WITH(kind,'seed_'),SAFE_CAST(token AS INT64),NULL) IGNORE NULLS) AS seeds,
 ARRAY_AGG(DISTINCT IF(ENDS_WITH(kind,'_aff'),signal,NULL) IGNORE NULLS) AS affs,
 ARRAY_AGG(DISTINCT IF(ENDS_WITH(kind,'_team'),signal,NULL) IGNORE NULLS) AS teams,
 ARRAY_AGG(DISTINCT IF(STARTS_WITH(kind,'context_'),token,NULL) IGNORE NULLS) AS keys
 FROM po_anchor_keys
), words AS (
 SELECT ARRAY_AGG(DISTINCT token) AS words FROM po_anchor_features,UNNEST(tokens) token
)
SELECT w,k,ts,block,seed,paper,doi,lookup_account,affs,teams,tokens
FROM (
 SELECT f.w,f.k,f.ts,f.block,f.seed,f.paper,f.doi,
 IF(f.account IN UNNEST(v.accounts),f.account,NULL) AS lookup_account,
 f.seed IN UNNEST(v.seeds) AS wanted_seed,
 ARRAY(SELECT DISTINCT x FROM UNNEST(f.institutions) x WHERE x IN UNNEST(v.affs) ORDER BY x) AS affs,
 ARRAY(SELECT DISTINCT x FROM UNNEST(f.coauthors) x WHERE x IN UNNEST(v.teams) ORDER BY x) AS teams,
 ARRAY(SELECT DISTINCT x FROM UNNEST(REGEXP_EXTRACT_ALL(
   REGEXP_REPLACE(NORMALIZE_AND_CASEFOLD(f.block,NFKD),r'\p{M}',''),r'[\p{L}]{2,}')) x
   WHERE x IN UNNEST(vw.words) ORDER BY x) AS tokens,
 v.keys AS wanted_pairs
 FROM `__FEATURES__` f CROSS JOIN wanted v CROSS JOIN words vw
 WHERE f.account IN UNNEST(v.accounts) OR f.seed IN UNNEST(v.seeds)
 OR EXISTS(SELECT 1 FROM UNNEST(f.institutions) x WHERE x IN UNNEST(v.affs))
 OR EXISTS(SELECT 1 FROM UNNEST(f.coauthors) x WHERE x IN UNNEST(v.teams))
)
WHERE lookup_account IS NOT NULL OR wanted_seed OR (
 (ARRAY_LENGTH(affs)>0 OR ARRAY_LENGTH(teams)>0)
 AND EXISTS(SELECT 1 FROM UNNEST(tokens) x,UNNEST(tokens) y
       WHERE x<y AND TO_JSON_STRING(STRUCT(x,y)) IN UNNEST(wanted_pairs))
)
