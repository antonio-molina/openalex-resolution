CREATE TEMP TABLE lm_key_anchors AS
SELECT k.kind,k.token,COUNT(*) AS members,
 ARRAY_AGG(STRUCT(k.ref,p.n,p.state,p.account,k.witnesses)
  ORDER BY (p.account IS NOT NULL AND k.kind='orcid') DESC,p.n DESC,k.ref LIMIT 5) AS anchors
FROM lm_key_members k JOIN lm_profiles p USING(ref)
WHERE p.unique_works AND p.account_count<=1 AND p.name_count<=16
GROUP BY k.kind,k.token HAVING COUNT(*)>=2
