CREATE TEMP TABLE rule_accounts AS
WITH known AS (
 SELECT compact,COUNT(*) AS positions,COUNT(DISTINCT w) AS works,
 COUNTIF(block IS NULL) AS unnamed,
 COUNT(DISTINCT block) AS distinct_names,ARRAY_AGG(DISTINCT block IGNORE NULLS ORDER BY block LIMIT 8) AS names,
 COUNTIF(code IN ('C','T','Y')) AS protected
 FROM rule_positions
 WHERE REGEXP_CONTAINS(compact,r'^[0-9]{15}[0-9X]$')
 GROUP BY compact
), checks AS (
 SELECT *,
 (SELECT MOD(12-MOD(SUM(CAST(SUBSTR(compact,i+1,1) AS INT64)*CAST(POW(2,15-i) AS INT64)),11),11)
  FROM UNNEST(GENERATE_ARRAY(0,14)) i) AS digit
 FROM known
)
SELECT * EXCEPT(digit) FROM checks WHERE SUBSTR(compact,16,1)=IF(digit=10,'X',CAST(digit AS STRING))
