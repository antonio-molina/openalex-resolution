CREATE TEMP TABLE lm_key_members AS
WITH remapped AS (
 SELECT p.kind,p.token,COALESCE(r.profile_ref,p.ref) AS ref,w
 FROM `__OLD_POSTS__` p LEFT JOIN lm_remap r ON p.ref=r.previous_ref
 CROSS JOIN UNNEST(p.witnesses) w
 WHERE p.kind IN ('orcid','seed_name')
)
SELECT kind,token,ref,
 ARRAY_AGG(w ORDER BY w.w DESC,w.k LIMIT 2) AS witnesses
FROM remapped GROUP BY kind,token,ref
