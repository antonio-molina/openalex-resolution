CREATE TEMP TABLE ar_cross_anchors AS
SELECT x.block,COUNT(*) AS refs,
 ARRAY_AGG(STRUCT(x.ref,x.witnesses) ORDER BY (p.state='grouped') DESC,p.account IS NOT NULL DESC,p.n DESC,x.ref LIMIT 12) AS anchors
FROM ar_cross_names x JOIN ar_p00 p USING(ref)
WHERE p.unique_papers AND p.aliases BETWEEN 1 AND 16
GROUP BY x.block HAVING COUNT(*) BETWEEN 2 AND 40
