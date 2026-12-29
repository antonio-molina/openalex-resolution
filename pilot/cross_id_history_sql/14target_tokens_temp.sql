CREATE TEMP TABLE xhist_target_tokens AS
SELECT f.w,f.k,f.ts,f.cohort,f.y,ARRAY(
 SELECT DISTINCT word FROM UNNEST(REGEXP_EXTRACT_ALL(REGEXP_REPLACE(
   NORMALIZE_AND_CASEFOLD(COALESCE(n.names[SAFE_OFFSET(f.k)],''),NFKD),r'\p{M}',''),r'[\p{L}]+')) word
 WHERE LENGTH(word)>=2 ORDER BY word
) AS tokens
FROM xhist_frame f JOIN `__NAMES__` n USING(w)
