SELECT disposition,COUNT(*) AS occurrences,
 COUNT(DISTINCT IF(disposition IN ('proposed_orcid_name','matched_2025_orcid_name','matched_2026_orcid_name'),
   provisional_identity_ref,NULL)) AS group_count,
 COUNTIF(provisional_identity_ref IS NULL OR LENGTH(provisional_identity_ref)!=64) AS invalid
FROM `singular-ally-404614.openalex_resolution_sept26_2014_2024_v1.authorship_assignments`
GROUP BY disposition ORDER BY disposition
