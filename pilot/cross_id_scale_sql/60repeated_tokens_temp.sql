CREATE TEMP TABLE xid_repeated_tokens AS
WITH names AS (
 SELECT DISTINCT block FROM xid_positions WHERE block IS NOT NULL
), tokens AS (
 SELECT block,ARRAY(
  SELECT word FROM UNNEST(REGEXP_EXTRACT_ALL(REGEXP_REPLACE(
   NORMALIZE_AND_CASEFOLD(block,NFKD),r'\p{M}',''),r'[\p{L}\p{Nl}\p{No}]+')) word
  WHERE LENGTH(word)>=2) AS words
 FROM names
)
SELECT block FROM tokens
WHERE ARRAY_LENGTH(words)>(SELECT COUNT(DISTINCT word) FROM UNNEST(words) word)
