CREATE TEMP TABLE xid_name_keys AS
WITH dictionary AS (
 SELECT DISTINCT block FROM `__CORPUS__` WHERE block IS NOT NULL
), tokens AS (
 SELECT block,ARRAY(
  SELECT DISTINCT word FROM UNNEST(REGEXP_EXTRACT_ALL(REGEXP_REPLACE(
    NORMALIZE_AND_CASEFOLD(block,NFKD),r'\p{M}',''),r'[\p{L}\p{Nl}\p{No}]+')) word
  WHERE LENGTH(word)>=2 ORDER BY word
 ) AS words
 FROM dictionary
)
SELECT block,IF(REGEXP_CONTAINS(block,r'\b(consortium|committee|collaboration|study group|investigators|task force|network|working group)\b'),
 [],ARRAY(SELECT TO_JSON_STRING(STRUCT(a,b)) FROM UNNEST(words) a CROSS JOIN UNNEST(words) b WHERE a<b)) AS pairs
FROM tokens
