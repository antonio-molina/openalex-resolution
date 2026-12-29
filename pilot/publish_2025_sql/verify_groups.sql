SELECT g.disposition,COUNT(*) AS group_count,SUM(g.authorship_count) AS occurrences,
 COUNTIF(g.authorship_count!=g.work_count OR (g.disposition='proposed_orcid_name' AND g.authorship_count<2)
   OR (g.disposition='matched_2026_orcid_name')!=(a.provisional_identity_ref IS NOT NULL)) AS invalid
FROM `singular-ally-404614.openalex_resolution_sept26_2025_v1.proposed_author_groups` g
LEFT JOIN `singular-ally-404614.openalex_resolution_sept26_2026_v1.proposed_author_groups` a USING(provisional_identity_ref)
GROUP BY g.disposition
