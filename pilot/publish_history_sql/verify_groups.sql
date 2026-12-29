SELECT h.disposition,COUNT(*) AS group_count,SUM(h.authorship_count) AS occurrences,
 COUNTIF(h.authorship_count!=h.work_count OR CASE h.disposition
  WHEN 'proposed_orcid_name' THEN h.work_count<2 OR a25.provisional_identity_ref IS NOT NULL
                                               OR a26.provisional_identity_ref IS NOT NULL
  WHEN 'matched_2025_orcid_name' THEN a25.disposition IS DISTINCT FROM 'proposed_orcid_name'
                                  OR a26.provisional_identity_ref IS NOT NULL
  WHEN 'matched_2026_orcid_name' THEN a26.provisional_identity_ref IS NULL
                                  OR IFNULL(a25.disposition='proposed_orcid_name',FALSE)
  ELSE TRUE END) AS invalid
FROM `singular-ally-404614.openalex_resolution_sept26_2014_2024_v1.proposed_author_groups` h
LEFT JOIN `singular-ally-404614.openalex_resolution_sept26_2025_v1.proposed_author_groups` a25 USING(provisional_identity_ref)
LEFT JOIN `singular-ally-404614.openalex_resolution_sept26_2026_v1.proposed_author_groups` a26 USING(provisional_identity_ref)
GROUP BY h.disposition
