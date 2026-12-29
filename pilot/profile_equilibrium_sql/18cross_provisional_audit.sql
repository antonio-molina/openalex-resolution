SELECT COUNT(*) AS subgroups,SUM(source_profiles-1) AS routes,SUM(bylines) AS bylines,
 COUNTIF(ARRAY_LENGTH(previous_refs)!=source_profiles OR
 ARRAY_LENGTH(source_witnesses)!=2 OR source_witnesses[SAFE_OFFSET(0)].paper=source_witnesses[SAFE_OFFSET(1)].paper) AS invalid
FROM eq_cross_draft
