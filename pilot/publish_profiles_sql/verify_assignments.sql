SELECT slice_end,disposition,COUNT(*) AS positions,
 COUNTIF(profile_ref IS NULL OR LENGTH(profile_ref)!=64 OR profile_state IS NULL) AS errors,
 COUNTIF(STARTS_WITH(disposition,'unresolved_') AND profile_state='held') AS case_overrides
FROM `singular-ally-404614.openalex_resolution_sept26_profiles_2014_2026_v1.authorship_assignments`
GROUP BY slice_end,disposition ORDER BY slice_end,disposition
