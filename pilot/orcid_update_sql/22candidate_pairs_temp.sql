CREATE TEMP TABLE rule_pairs AS
WITH profile_dois AS (SELECT DISTINCT profile,doi FROM rule_profile_works),
pairs AS (
 SELECT t.w,t.k,t.y,t.n,t.block,t.account,t.account_context_complete,t.account_total,
 p.profile, p.account AS candidate_account, p.names, p.active,
 h.profile IS NOT NULL AS duplicate_work,
 d.profile IS NOT NULL AS duplicate_doi,
 p.profile IN UNNEST(t.seed_refs) AS seed_candidate,
 ARRAY(SELECT tok FROM UNNEST(REGEXP_EXTRACT_ALL(
   REGEXP_REPLACE(NORMALIZE(t.block,NFD),r'\p{M}',''),r'[\p{L}\p{Nl}\p{No}]+')) tok ORDER BY tok) AS target_tokens
 FROM rule_targets t CROSS JOIN UNNEST(t.refs) ref
 JOIN rule_profiles p ON p.profile=ref JOIN work_scope w ON w.w=t.w
 LEFT JOIN rule_profile_works h ON h.profile=p.profile AND h.w=t.w
 LEFT JOIN profile_dois d ON d.profile=p.profile AND d.doi=w.doi
 WHERE NOT t.guard AND NOT t.overflow AND p.account=t.account
), variant_inputs AS (
 SELECT * EXCEPT(names), ARRAY(
  SELECT AS STRUCT alias, ARRAY(SELECT tok FROM UNNEST(REGEXP_EXTRACT_ALL(
    REGEXP_REPLACE(NORMALIZE(alias,NFD),r'\p{M}',''),r'[\p{L}\p{Nl}\p{No}]+')) tok ORDER BY tok) AS tokens
  FROM UNNEST(names) alias) AS name_variant_list
 FROM pairs
), assessed AS (
 SELECT *, ARRAY(
  SELECT AS STRUCT v.alias,
      TO_JSON_STRING(target_tokens)=TO_JSON_STRING(v.tokens)
      OR ((SELECT COUNT(DISTINCT tok) FROM UNNEST(target_tokens) tok
           WHERE LENGTH(tok)>1 AND tok IN UNNEST(v.tokens))>=2
        AND ((ARRAY_LENGTH(target_tokens)<=ARRAY_LENGTH(v.tokens)
          AND (SELECT COUNT(DISTINCT tok) FROM UNNEST(target_tokens) tok)=ARRAY_LENGTH(target_tokens)
          AND (SELECT COUNTIF(tok IN UNNEST(v.tokens) OR
                 (LENGTH(tok)=1 AND tok IN UNNEST(ARRAY(
                   SELECT SUBSTR(x,1,1) FROM UNNEST(v.tokens) x WHERE LENGTH(x)>1))))
                FROM UNNEST(target_tokens) tok)=ARRAY_LENGTH(target_tokens))
          OR (ARRAY_LENGTH(v.tokens)<=ARRAY_LENGTH(target_tokens)
          AND (SELECT COUNT(DISTINCT tok) FROM UNNEST(v.tokens) tok)=ARRAY_LENGTH(v.tokens)
          AND (SELECT COUNTIF(tok IN UNNEST(target_tokens) OR
                 (LENGTH(tok)=1 AND tok IN UNNEST(ARRAY(
                   SELECT SUBSTR(x,1,1) FROM UNNEST(target_tokens) x WHERE LENGTH(x)>1))))
                FROM UNNEST(v.tokens) tok)=ARRAY_LENGTH(v.tokens)))) AS compatible,
      REGEXP_CONTAINS(IFNULL(block,''),r'^\p{Latin}+( \p{Latin}+)+$')
      AND REGEXP_CONTAINS(v.alias,r'^\p{Latin}+( \p{Latin}+)+$')
      AND (SELECT COUNTIF(LENGTH(tok)=1) FROM UNNEST(target_tokens) tok)=0
      AND (SELECT COUNTIF(LENGTH(tok)=1) FROM UNNEST(v.tokens) tok)=0
      AND (SELECT COUNTIF(tok IN UNNEST(v.tokens)) FROM UNNEST(target_tokens) tok)=0 AS conflict
    FROM UNNEST(name_variant_list) v) AS comparisons
 FROM variant_inputs
)

SELECT w,k,y,n,block,profile,account,account_total,candidate_account,
 IFNULL(account=candidate_account,FALSE) AS same_valid_raw_account,seed_candidate,account_context_complete,
 IFNULL((SELECT COUNTIF(LENGTH(tok)>1)>=2 FROM UNNEST(target_tokens) tok)
  AND (SELECT COUNTIF(alias=block)>0 FROM UNNEST(comparisons)),FALSE) AS exact_full_name,
 IFNULL((SELECT COUNTIF(LENGTH(tok)>1)>=2 FROM UNNEST(target_tokens) tok)
  AND (SELECT COUNT(*)>0 AND COUNTIF(NOT compatible)=0 FROM UNNEST(comparisons)),FALSE) AS compatible_full_name,
 NOT active OR duplicate_work OR duplicate_doi OR IFNULL(account!=candidate_account,FALSE)
  OR EXISTS (SELECT 1 FROM UNNEST(comparisons) WHERE conflict) AS blocked
FROM assessed
