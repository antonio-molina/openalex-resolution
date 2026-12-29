CREATE TEMP TABLE misalignment_positions AS
WITH histories AS (
 SELECT c.profile_ref,f.account,c.w,c.ts,c.doi,f.canonical_name,f.decision,f.name_state,
   COUNT(*) AS positions,COUNTIF(c.account=f.account) AS account_positions,
   ARRAY_AGG(STRUCT(c.k,c.raw_name,c.account,c.member) ORDER BY c.k) AS observations
 FROM hold_current c JOIN misalignment_frame f USING(profile_ref)
 WHERE c.exact_key
 GROUP BY c.profile_ref,f.account,c.w,c.ts,c.doi,f.canonical_name,f.decision,f.name_state
), tokens AS (
 SELECT h.*,n.names,
   ARRAY(SELECT DISTINCT x FROM UNNEST(REGEXP_EXTRACT_ALL(
       REGEXP_REPLACE(NORMALIZE_AND_CASEFOLD(h.canonical_name,NFKD),r'\p{M}',''),r'[\p{L}]{2,}')) x) AS owner_tokens
 FROM histories h JOIN `__NAMES__` n USING(w)
 WHERE account_positions>0
), marked AS (
 SELECT * EXCEPT(owner_tokens,names),
   ARRAY(SELECT k FROM UNNEST(names) name WITH OFFSET k WHERE (
     SELECT COUNT(DISTINCT x) FROM UNNEST(REGEXP_EXTRACT_ALL(
       REGEXP_REPLACE(NORMALIZE_AND_CASEFOLD(name,NFKD),r'\p{M}',''),r'[\p{L}]{2,}')) x
       WHERE x IN UNNEST(owner_tokens))>=2 ORDER BY k) AS owner_offsets,
   EXISTS (SELECT 1 FROM UNNEST(observations) o WHERE o.account=tokens.account AND
     NOT EXISTS (SELECT 1 FROM UNNEST(REGEXP_EXTRACT_ALL(
       REGEXP_REPLACE(NORMALIZE_AND_CASEFOLD(o.raw_name,NFKD),r'\p{M}',''),r'[\p{L}]{2,}')) x
       WHERE x IN UNNEST(owner_tokens))) AS distinct_name,
   names AS raw_names
 FROM tokens
)
SELECT *, distinct_name AND (ARRAY_LENGTH(owner_offsets)>0 OR account_positions>1) AS coauthor_candidate
FROM marked
