CREATE TEMP TABLE ar_variant_anchors AS
SELECT a.seed,COUNT(*) AS refs,
 ARRAY_AGG(STRUCT(a.ref,a.witnesses) ORDER BY (p.state='grouped') DESC,p.account IS NOT NULL DESC,p.n DESC,a.ref LIMIT 12) AS anchors
FROM ar_variant_members a JOIN ar_p00 p USING(ref)
WHERE p.unique_papers AND p.aliases BETWEEN 1 AND 16
GROUP BY a.seed HAVING COUNT(*) BETWEEN 2 AND 40
