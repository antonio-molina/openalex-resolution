CREATE TEMP TABLE ar_postings AS
WITH positioned AS (
 SELECT b.ref,b.w,b.k,b.ts,b.account,b.block,b.paper,f.seed,h.subfield,h.year,
   ARRAY(SELECT FARM_FINGERPRINT(x) FROM UNNEST(f.institutions) x LIMIT 4) AS aff,
   ARRAY(SELECT FARM_FINGERPRINT(x) FROM UNNEST(f.coauthors) x LIMIT 6) AS team
 FROM ar_base b JOIN `__FEATURES__` f USING(w,k,ts)
 JOIN `__WORKS__` h USING(w,ts)
 WHERE b.block IS NOT NULL AND ARRAY_LENGTH(REGEXP_EXTRACT_ALL(b.block,r'[\p{L}]{2,}'))>=2
  AND NOT REGEXP_CONTAINS(b.block,r'\b(consortium|committee|collaboration|study group|investigators|task force|network|working group)\b')
)
SELECT p.ref,key.kind,key.token,
 ARRAY_AGG(STRUCT(p.w,p.k,p.ts,p.block,p.paper,p.subfield,p.year,p.aff,p.team)
   ORDER BY (ARRAY_LENGTH(p.aff)+ARRAY_LENGTH(p.team)) DESC,p.w DESC,p.k LIMIT 2) AS witnesses
FROM positioned p CROSS JOIN UNNEST([
 STRUCT('orcid' AS kind,p.account AS token),
 STRUCT('seed',IF(p.seed>0,CONCAT(p.seed,':',p.block),NULL))
]) key
WHERE key.token IS NOT NULL GROUP BY p.ref,key.kind,key.token
