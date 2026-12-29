CREATE TEMP TABLE ar_cross_names AS
WITH positioned AS (
 SELECT p.ref,w FROM ar_postings p CROSS JOIN UNNEST(p.witnesses) w
 WHERE p.kind='seed' AND (ARRAY_LENGTH(w.aff)>0 OR ARRAY_LENGTH(w.team)>0)
)
SELECT ref,w.block AS block,
 ARRAY_AGG(w ORDER BY (ARRAY_LENGTH(w.aff)+ARRAY_LENGTH(w.team)) DESC,w.w DESC,w.k LIMIT 3) AS witnesses
FROM positioned GROUP BY ref,block
