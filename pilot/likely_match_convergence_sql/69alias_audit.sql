SELECT COUNT(*) AS alias_rows,COUNT(DISTINCT a.previous_ref) AS unique_sources,
 COUNTIF(t.ref IS NULL OR s.ref IS NOT NULL OR a.previous_ref=a.profile_ref) AS invalid
FROM lm_remap a
LEFT JOIN lm_initial t ON a.profile_ref=t.ref
LEFT JOIN lm_initial s ON a.previous_ref=s.ref
