CREATE TEMP TABLE corrected_seed_frame AS
SELECT seed,COUNT(*) AS positions,COUNT(DISTINCT profile_ref) AS profiles,
 COUNT(DISTINCT IF(profile_state!='provisional',profile_ref,NULL)) AS established_refs,
 COUNTIF(corrected) AS corrected_positions
FROM corrected_corpus WHERE seed IS NOT NULL AND seed>0
GROUP BY seed HAVING COUNT(DISTINCT profile_ref)>1
