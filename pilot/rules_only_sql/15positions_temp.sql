CREATE TEMP TABLE rule_positions AS
WITH positioned AS (
 SELECT r.w,r.y,r.n,k,a.seed,
 NULLIF(TRIM(REGEXP_REPLACE(NORMALIZE_AND_CASEFOLD(a.name,NFKC),r'\s+',' ')),'') AS block,
 NULLIF(REGEXP_REPLACE(REGEXP_REPLACE(UPPER(TRIM(a.account)),r'^HTTPS?://(WWW\.)?ORCID\.ORG/',''),r'[-\s]',''),'') AS compact,
 SUBSTR(s.dispositions,k+1,1) AS code,s.group_refs_hex,s.dispositions
 FROM raw_core r JOIN work_scope s USING(w) CROSS JOIN UNNEST(r.authors) a WITH OFFSET k
)
SELECT w,y,n,k,seed,block,compact,code,
 IF(code IN ('P','W','X'),FROM_HEX(SUBSTR(group_refs_hex,
  64*ARRAY_LENGTH(REGEXP_EXTRACT_ALL(SUBSTR(dispositions,1,k),r'[PWX]'))+1,64)),NULL) AS profile
FROM positioned
