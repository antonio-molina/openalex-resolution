CREATE TEMP TABLE xhist_wanted_blocks AS
WITH target_tokens AS (
 SELECT DISTINCT token FROM xhist_target_tokens, UNNEST(tokens) token
), established_blocks AS (
 SELECT DISTINCT block FROM xhist_corpus WHERE block IS NOT NULL
)
SELECT b.block,ARRAY_AGG(DISTINCT word ORDER BY word) AS tokens
FROM established_blocks b CROSS JOIN UNNEST(REGEXP_EXTRACT_ALL(REGEXP_REPLACE(
 NORMALIZE_AND_CASEFOLD(b.block,NFKD),r'\p{M}',''),r'[\p{L}]+')) word
JOIN target_tokens t ON t.token=word
GROUP BY b.block HAVING COUNT(DISTINCT word)>=2
