CREATE TEMP TABLE xctx_target_context AS
SELECT t.w,t.k,
 __AFFILIATION_KEYS__ AS institutions,
 ARRAY(SELECT DISTINCT TRIM(REGEXP_REPLACE(REGEXP_REPLACE(NORMALIZE_AND_CASEFOLD(u.block,NFKD),
     r'\p{M}',''),r'[^\p{L}]+',' '))
   FROM UNNEST(team.members) u
   WHERE u.k!=t.k AND u.frequency BETWEEN 1 AND 64 AND u.block IS NOT NULL) AS coauthors
FROM xctx_target_tokens t JOIN `__AFFILIATIONS__` a USING(w)
LEFT JOIN `__TEAMS__` team USING(w)
