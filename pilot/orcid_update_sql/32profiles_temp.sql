CREATE TEMP TABLE update_profiles AS
WITH picks AS (
 SELECT o.account,ARRAY_AGG(STRUCT(o.block AS normalized_name,o.w,o.k)
       ORDER BY ARRAY_LENGTH(REGEXP_EXTRACT_ALL(o.block,r'[\p{L}]{2,}')) DESC, LENGTH(o.block) DESC,
                o.y DESC,o.w DESC,o.k LIMIT 1)[OFFSET(0)] AS example
 FROM update_occurrences o JOIN update_compatible_accounts c USING(account)
 WHERE c.decision='eligible_new' AND o.status='eligible_occurrence'
 GROUP BY o.account
)
SELECT c.account,TO_HEX(c.anchor.ref) AS ref,c.anchor.display_name AS canonical_name,
 NULLIF(TRIM(REGEXP_REPLACE(NORMALIZE_AND_CASEFOLD(c.anchor.display_name,NFKC),r'\s+',' ')),'') AS normal,
 FALSE AS is_new
FROM update_compatible_accounts c WHERE c.decision='eligible_existing'
UNION ALL
SELECT p.account,TO_HEX(SHA256(TO_JSON_STRING(STRUCT('orcid-standalone-cluster-v1' AS policy,p.account AS account)))) AS ref,
 s.authors[OFFSET(p.example.k)].name AS canonical_name,p.example.normalized_name AS normal,TRUE AS is_new
FROM picks p JOIN raw_core s ON p.example.w=s.w
