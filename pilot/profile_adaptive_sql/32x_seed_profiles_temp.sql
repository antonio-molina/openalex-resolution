CREATE TEMP TABLE ar_variant_members AS
SELECT SPLIT(p.token,':')[SAFE_OFFSET(0)] AS seed,p.ref,
 ARRAY_AGG(w ORDER BY (ARRAY_LENGTH(w.aff)+ARRAY_LENGTH(w.team)) DESC,w.w DESC,w.k LIMIT 3) AS witnesses
FROM ar_postings p CROSS JOIN UNNEST(p.witnesses) w
WHERE p.kind='seed' AND (ARRAY_LENGTH(w.aff)>0 OR ARRAY_LENGTH(w.team)>0)
GROUP BY seed,p.ref
