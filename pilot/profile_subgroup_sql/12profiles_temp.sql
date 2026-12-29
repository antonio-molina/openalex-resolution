CREATE TEMP TABLE sub_profiles AS
WITH conflicts AS (
 SELECT account FROM sub_positions WHERE account IS NOT NULL GROUP BY account HAVING COUNT(DISTINCT block)>1
)
SELECT ref,COUNT(*) AS n,ANY_VALUE(state) AS state,ANY_VALUE(block) AS block,MAX(p.account) AS account,
 COUNTIF(held OR repeated OR c.account IS NOT NULL)=0
  AND COUNT(DISTINCT state)=1 AND COUNT(DISTINCT block)=1
  AND COUNTIF(block IS NULL OR ARRAY_LENGTH(REGEXP_EXTRACT_ALL(block,r'[\p{L}]{2,}'))<2
   OR REGEXP_CONTAINS(block,r'\b(consortium|committee|collaboration|study group|investigators|task force|network|working group)\b'))=0
  AND COUNT(DISTINCT p.account)<=1 AND COUNT(DISTINCT w)=COUNT(*) AS safe
FROM sub_positions p LEFT JOIN conflicts c ON c.account=p.account
GROUP BY ref
