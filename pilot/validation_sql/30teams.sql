WITH scoped AS (
 SELECT id,ts,k,block,compact FROM universe WHERE id IN (SELECT id FROM focus)
), plausible AS (
 SELECT DISTINCT compact FROM scoped
 WHERE REGEXP_CONTAINS(compact,r'^[0-9]{15}[0-9X]$')
), checked AS (
 SELECT compact,
 (SELECT MOD(12-MOD(SUM(CAST(SUBSTR(compact,i+1,1) AS INT64)*CAST(POW(2,15-i) AS INT64)),11),11)
  FROM UNNEST(GENERATE_ARRAY(0,14)) i) digit
 FROM plausible
), accounts AS (
 SELECT compact FROM checked WHERE SUBSTR(compact,16,1)=IF(digit=10,'X',CAST(digit AS STRING))
), strict AS (
 SELECT compact FROM universe JOIN accounts USING(compact)
 GROUP BY compact HAVING COUNT(*)=COUNT(DISTINCT id) AND COUNT(DISTINCT block)=1 AND COUNTIF(block IS NULL)=0
)
SELECT s.id,s.ts,COUNT(*) n,
 ARRAY_AGG(STRUCT(s.k,
 IF(s.block IS NULL,NULL,TO_HEX(SHA256(s.block))) AS name_token,
 IF(a.compact IS NULL,NULL,TO_HEX(SHA256(s.compact))) AS account_token,
 t.compact IS NOT NULL AS consistent) ORDER BY s.k) team
FROM scoped s LEFT JOIN accounts a USING(compact) LEFT JOIN strict t USING(compact)
GROUP BY s.id,s.ts ORDER BY s.id
