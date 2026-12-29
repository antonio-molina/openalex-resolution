WITH flagged AS (
 SELECT profile_ref,LOGICAL_OR(flagged_in_slice_end=2025) AS held25,
 LOGICAL_OR(flagged_in_slice_end=2024) AS held_history
 FROM `singular-ally-404614.openalex_resolution_sept26_profiles_2014_2026_v1.profile_hold_events` GROUP BY profile_ref
), cases AS (
 SELECT DISTINCT profile_ref FROM `singular-ally-404614.openalex_resolution_sept26_profiles_2014_2026_v1.case_profile_holds`
)
SELECT COUNTIF(p.profile_state='grouped_on_hold') AS held_profiles,
 COUNTIF(p.profile_state IS DISTINCT FROM IF(f.profile_ref IS NULL AND c.profile_ref IS NULL,'grouped','grouped_on_hold')
 OR (IFNULL(f.held25,FALSE) AND (p.authorships_2025>0 OR p.historical_authorships>0))
 OR (IFNULL(f.held_history,FALSE) AND p.historical_authorships>0)) AS errors,
 (SELECT COUNT(*) FROM flagged) AS flagged_refs,
 (SELECT COUNT(*) FROM flagged WHERE held25) AS prior_2025_flags,
 (SELECT COUNT(*) FROM flagged WHERE held_history) AS historical_flags,
 (SELECT COUNT(DISTINCT case_id) FROM `singular-ally-404614.openalex_resolution_sept26_profiles_2014_2026_v1.multiple_orcid_holds`) AS held_cases,
 (SELECT COUNT(*) FROM `singular-ally-404614.openalex_resolution_sept26_profiles_2014_2026_v1.multiple_orcid_holds`) AS held_endpoints,
 (SELECT COUNT(*) FROM `singular-ally-404614.openalex_resolution_sept26_profiles_2014_2026_v1.case_profile_holds`) AS grouped_case_endpoints,
 (SELECT COUNT(*) FROM cases) AS case_held_group_refs
FROM `singular-ally-404614.openalex_resolution_sept26_profiles_2014_2026_v1.group_profiles` p
LEFT JOIN flagged f USING(profile_ref) LEFT JOIN cases c USING(profile_ref)
