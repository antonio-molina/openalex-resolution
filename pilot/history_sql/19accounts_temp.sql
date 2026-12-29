CREATE TEMP TABLE account_dictionary AS
WITH valid_shape AS (
 SELECT DISTINCT compact FROM (SELECT compact FROM universe UNION ALL SELECT compact FROM prior_positions)
 WHERE REGEXP_CONTAINS(compact,r'^[0-9]{15}[0-9X]$')
), checksum AS (
 SELECT compact,
 (SELECT MOD(12-MOD(SUM(CAST(SUBSTR(compact,i+1,1) AS INT64)*CAST(POW(2,15-i) AS INT64)),11),11)
  FROM UNNEST(GENERATE_ARRAY(0,14)) i) digit
 FROM valid_shape
)
SELECT compact FROM checksum WHERE SUBSTR(compact,16,1)=IF(digit=10,'X',CAST(digit AS STRING))
