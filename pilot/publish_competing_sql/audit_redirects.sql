SELECT COUNT(*) AS redirects, COUNT(*)-COUNT(DISTINCT r.previous_ref) AS duplicate_refs,
       COUNTIF(r.previous_ref=r.profile_ref OR a.profile_ref IS NULL OR b.profile_ref IS NULL OR s.previous_ref IS NOT NULL
              OR a.profile_state!='grouped' OR b.profile_state!='grouped'
              OR (NULLIF(a.orcid,'') IS NOT NULL AND NULLIF(b.orcid,'') IS NOT NULL AND a.orcid!=b.orcid)) AS bad_redirects,
       COUNT(DISTINCT r.profile_ref) AS survivors
FROM `__DEST__.profile_redirects` r
LEFT JOIN `__BASE__.group_profiles` a ON a.profile_ref=r.previous_ref
LEFT JOIN `__BASE__.group_profiles` b ON b.profile_ref=r.profile_ref
LEFT JOIN `__DEST__.profile_redirects` s ON s.previous_ref=r.profile_ref
