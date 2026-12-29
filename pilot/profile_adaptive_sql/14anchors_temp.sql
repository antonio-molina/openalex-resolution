CREATE TEMP TABLE ar_anchors AS
SELECT x.kind,x.token,COUNT(*) AS members,
 ARRAY_AGG(STRUCT(x.ref,p.state,p.n,x.witnesses) ORDER BY (p.state='grouped') DESC,p.account IS NOT NULL DESC,p.n DESC,x.ref LIMIT 8) AS anchors
FROM ar_postings x JOIN ar_p00 p USING(ref)
WHERE p.unique_papers AND p.aliases BETWEEN 1 AND 16
GROUP BY x.kind,x.token HAVING COUNT(*)>1
