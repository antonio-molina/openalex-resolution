CREATE TEMP TABLE lm_base_anchors AS
SELECT a.kind,a.token,COUNT(*) AS members,
 ARRAY_AGG(STRUCT(a.ref,p.n,p.state,a.witnesses) ORDER BY p.account IS NOT NULL DESC,p.n DESC,a.ref LIMIT 5) AS anchors
FROM lm_base_posts a JOIN lm_profiles p USING(ref)
WHERE p.unique_works AND p.account_count<=1 AND p.name_count<=16
GROUP BY a.kind,a.token
HAVING COUNT(*)>=2
