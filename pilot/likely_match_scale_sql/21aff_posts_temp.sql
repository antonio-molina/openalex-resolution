CREATE TEMP TABLE lm_aff_posts AS
SELECT kind,token,p.ref,
 ARRAY_AGG(STRUCT(p.w,p.k,p.ts,p.block,p.seed,p.account,p.paper) ORDER BY p.w DESC,p.k LIMIT 2) AS witnesses
FROM lm_positions p JOIN lm_works h USING(w,ts)
CROSS JOIN UNNEST(p.institutions) aff
CROSS JOIN UNNEST([
 STRUCT('context_aff' AS kind,CONCAT(p.block,'|',aff) AS token),
 STRUCT('context_aff_field' AS kind,IF(h.subfield IS NULL,NULL,CONCAT(p.block,'|',aff,'|',h.subfield)) AS token),
 STRUCT('seed_aff' AS kind,IF(p.seed>0,CONCAT(CAST(p.seed AS STRING),'|',aff),NULL) AS token)
])
WHERE p.block IS NOT NULL AND token IS NOT NULL
GROUP BY kind,token,p.ref
