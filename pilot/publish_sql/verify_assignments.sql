SELECT disposition,COUNT(*) occurrences,COUNT(DISTINCT provisional_identity_ref) AS proposals
FROM `singular-ally-404614.openalex_resolution_sept26_2026_v1.authorship_assignments`
GROUP BY disposition ORDER BY disposition
