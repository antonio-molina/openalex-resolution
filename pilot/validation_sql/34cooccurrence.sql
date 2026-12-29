WITH target AS (
 SELECT DISTINCT compact FROM focus WHERE REGEXP_CONTAINS(compact,r'^[0-9]{15}[0-9X]$')
), hits AS (
 SELECT DISTINCT id,compact FROM universe JOIN target USING(compact)
), paired AS (
 SELECT a.compact first_account,b.compact second_account,COUNT(*) works
 FROM hits a JOIN hits b ON a.id=b.id AND a.compact<b.compact GROUP BY 1,2
)
SELECT TO_HEX(SHA256(first_account)) first_token,TO_HEX(SHA256(second_account)) second_token,works
FROM paired ORDER BY first_token,second_token
