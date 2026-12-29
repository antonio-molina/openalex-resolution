CREATE TEMP TABLE ef_target_features AS
WITH wanted AS (
 SELECT ARRAY_AGG(DISTINCT account IGNORE NULLS) AS accounts,
   ARRAY_AGG(DISTINCT IF(seed>0,seed,NULL) IGNORE NULLS) AS seeds
 FROM ef_incoming WHERE control_state='provisional' AND NOT held
), words AS (
 SELECT ARRAY_AGG(DISTINCT token) AS words FROM ef_incoming,UNNEST(tokens) token
 WHERE control_state='provisional' AND NOT held
), contexts AS (
 SELECT ARRAY(SELECT DISTINCT x FROM ef_incoming,UNNEST(institutions) x WHERE control_state='provisional' AND NOT held) AS affs,
        ARRAY(SELECT DISTINCT x FROM ef_incoming,UNNEST(coauthors) x WHERE control_state='provisional' AND NOT held) AS teams
)
SELECT f.w,f.k,f.ts,f.block,f.seed,f.paper,
 IF(f.account IN UNNEST(v.accounts),f.account,NULL) AS lookup_account,
 ARRAY(SELECT DISTINCT x FROM UNNEST(f.institutions) x WHERE x IN UNNEST(c.affs) ORDER BY x) AS affs,
 ARRAY(SELECT DISTINCT x FROM UNNEST(f.coauthors) x WHERE x IN UNNEST(c.teams) ORDER BY x) AS teams,
 ARRAY(SELECT DISTINCT x FROM UNNEST(REGEXP_EXTRACT_ALL(f.block,r'[\p{L}]{2,}')) x WHERE x IN UNNEST(vw.words) ORDER BY x) AS tokens
FROM `__FEATURES__` f CROSS JOIN wanted v CROSS JOIN contexts c CROSS JOIN words vw
WHERE f.account IN UNNEST(v.accounts) OR f.seed IN UNNEST(v.seeds)
 OR (EXISTS(SELECT 1 FROM UNNEST(f.institutions) x WHERE x IN UNNEST(c.affs))
      OR EXISTS(SELECT 1 FROM UNNEST(f.coauthors) x WHERE x IN UNNEST(c.teams)))
 AND EXISTS(SELECT 1 FROM UNNEST(REGEXP_EXTRACT_ALL(f.block,r'[\p{L}]{2,}')) x WHERE x IN UNNEST(vw.words))
