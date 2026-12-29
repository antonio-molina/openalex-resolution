WITH candidates AS (
 SELECT COUNT(*) AS n,COUNT(DISTINCT d.previous_ref) AS unique_sources,
  COUNTIF(f.profile_ref IS NULL OR t.profile_ref IS NOT NULL OR d.previous_ref=d.profile_ref) AS invalid
 FROM lm_redirects d LEFT JOIN lm_final_profiles f ON d.profile_ref=f.profile_ref
 LEFT JOIN lm_final_profiles t ON d.previous_ref=t.profile_ref
), new_profiles AS (
 SELECT COUNT(*) AS n FROM lm_final_profiles p LEFT JOIN lm_initial b ON p.profile_ref=b.ref WHERE b.ref IS NULL
), existing AS (
 SELECT COUNT(*) AS n,COUNTIF(removed.profile_ref IS NOT NULL) AS repointed,
 COUNTIF(invalid.previous_ref IS NOT NULL) AS overlap
 FROM `__RELEASE__.profile_redirects` r
 LEFT JOIN lm_redirects removed ON r.profile_ref=removed.previous_ref
 LEFT JOIN lm_redirects invalid ON r.previous_ref=invalid.previous_ref
)
SELECT c.n AS retired_profiles,c.unique_sources,c.invalid,
 n.n AS created_profiles,e.n AS historic_redirects_preserved,e.repointed,e.overlap AS historic_source_overlap
FROM candidates c CROSS JOIN new_profiles n CROSS JOIN existing e
